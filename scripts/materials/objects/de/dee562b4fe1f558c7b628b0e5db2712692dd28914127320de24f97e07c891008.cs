// Static first-person display repair. Source pronoun values remain game identities.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using Mono.Cecil;
using Mono.Cecil.Cil;

public class FirstPersonConfig {
    public string input;
    public string output;
    public Dictionary<string,string> alias_edits;
}

public static class PatchFirstPerson {
    static JavaScriptSerializer Json=new JavaScriptSerializer {MaxJsonLength=Int32.MaxValue};
    static ModuleDefinition Read(string path) {
        var r=new DefaultAssemblyResolver();r.AddSearchDirectory(Path.GetDirectoryName(path));
        r.AddSearchDirectory(Path.Combine(Directory.GetCurrentDirectory(),"source","The_Hand_of_the_Crownbearer_Data","Managed"));
        return ModuleDefinition.ReadModule(path,new ReaderParameters{AssemblyResolver=r,ReadingMode=ReadingMode.Immediate});
    }
    static IEnumerable<TypeDefinition> Types(TypeDefinition t) {
        yield return t;foreach(var n in t.NestedTypes)foreach(var v in Types(n))yield return v;
    }
    static IEnumerable<MethodDefinition> Methods(ModuleDefinition m) {
        return m.Types.SelectMany(t=>Types(t)).SelectMany(t=>t.Methods);
    }
    static object Export(MethodDefinition m) {
        if(!m.HasBody)return new{name=m.FullName,body=false};
        var code=m.Body.Instructions;
        return new{name=m.FullName,locals=m.Body.Variables.Select(v=>v.VariableType.FullName).ToArray(),
            instructions=code.Select(i=> {
                object v=i.Operand;
                if(v is Instruction)v=code.IndexOf((Instruction)v);
                else if(v is Instruction[])v=((Instruction[])v).Select(x=>code.IndexOf(x)).ToArray();
                else if(v is VariableDefinition)v=((VariableDefinition)v).Index;
                else if(v is ParameterDefinition)v=((ParameterDefinition)v).Index+(m.HasThis?1:0);
                else if(v is MethodReference) {
                    var c=(MethodReference)v;v=new{method=c.FullName,owner=c.DeclaringType.FullName,name=c.Name,
                        args=c.Parameters.Count,has_this=c.HasThis,returns=c.ReturnType.FullName};
                } else if(v is FieldReference)v=((FieldReference)v).FullName;
                else if(v is TypeReference)v=((TypeReference)v).FullName;
                return new{op=i.OpCode.Name,value=v};
            }).ToArray()};
    }
    static void Build(FirstPersonConfig cfg) {
        Directory.CreateDirectory(cfg.output);
        foreach(var filename in new[]{"Utage.dll","Assembly-CSharp.dll"}) {
            string output=Path.Combine(cfg.output,filename);
            if(File.Exists(output))throw new Exception("Preserve candidate "+output);
            using(var m=Read(Path.Combine(cfg.input,filename))) {
                if(filename=="Utage.dll") {
                    var ui=m.Types.Single(t=>t.FullName=="Utage.TextGetUI");
                    var make=ui.Methods.Single(v=>v.Name=="CrownChineseBuildAliases");
                    var list=make.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ldstr).ToArray();
                    var found=new HashSet<string>();
                    for(int n=0;n<list.Length;n+=2) {
                        string key=(string)list[n].Operand;
                        if(cfg.alias_edits.ContainsKey(key)) {list[n+1].Operand=cfg.alias_edits[key];found.Add(key);}
                    }
                    var add=(MethodReference)make.Body.Instructions.First(i=>i.OpCode==OpCodes.Callvirt).Operand;
                    var il=make.Body.GetILProcessor();var ret=make.Body.Instructions.Last();
                    foreach(var pair in cfg.alias_edits.Where(p=>!found.Contains(p.Key)).OrderBy(p=>p.Key,StringComparer.Ordinal)) {
                        foreach(var ins in new[]{Instruction.Create(OpCodes.Dup),Instruction.Create(OpCodes.Ldstr,pair.Key),
                            Instruction.Create(OpCodes.Ldstr,pair.Value),Instruction.Create(OpCodes.Callvirt,add)})il.InsertBefore(ret,ins);
                    }
                    var pronoun=new MethodDefinition("CrownChineseFirstPerson",MethodAttributes.Public|MethodAttributes.Static|MethodAttributes.HideBySig,m.TypeSystem.String);
                    pronoun.Parameters.Add(new ParameterDefinition("value",ParameterAttributes.None,m.TypeSystem.String));ui.Methods.Add(pronoun);
                    il=pronoun.Body.GetILProcessor();
                    var equal=m.ImportReference(typeof(string).GetMethod("Equals",new Type[]{typeof(string),typeof(string)}));
                    var chinese=Instruction.Create(OpCodes.Ldstr,"我");
                    foreach(var jp in new[]{"僕","私","俺"}) {
                        il.Append(Instruction.Create(OpCodes.Ldarg_0));il.Append(Instruction.Create(OpCodes.Ldstr,jp));
                        il.Append(Instruction.Create(OpCodes.Call,equal));il.Append(Instruction.Create(OpCodes.Brtrue,chinese));
                    }
                    il.Append(Instruction.Create(OpCodes.Ldarg_0));il.Append(Instruction.Create(OpCodes.Ret));
                    il.Append(chinese);il.Append(Instruction.Create(OpCodes.Ret));pronoun.Body.MaxStackSize=2;
                    var param=ui.Methods.Single(v=>v.Name=="CrownChineseDisplayParameter");
                    var first=param.Body.Instructions[0];il=param.Body.GetILProcessor();
                    var convert=Instruction.Create(OpCodes.Ldarg_1);
                    var prefix=new[]{Instruction.Create(OpCodes.Ldarg_0),Instruction.Create(OpCodes.Ldstr,"ME"),
                        Instruction.Create(OpCodes.Call,equal),Instruction.Create(OpCodes.Brtrue,convert),
                        Instruction.Create(OpCodes.Ldarg_0),Instruction.Create(OpCodes.Ldstr,"PlayerSystemME"),
                        Instruction.Create(OpCodes.Call,equal),Instruction.Create(OpCodes.Brfalse,first),
                        convert,Instruction.Create(OpCodes.Call,pronoun),Instruction.Create(OpCodes.Ret)};
                    foreach(var ins in prefix)il.InsertBefore(first,ins);
                    param.Body.MaxStackSize=Math.Max(2,param.Body.MaxStackSize);
                } else {
                    var methods=Methods(m).ToArray();
                    var stored=methods.Single(v=>v.Name=="CrownChineseChoiceStoredValue");
                    var identity=methods.Single(v=>v.Name=="CrownChineseChoiceIdentity");
                    // Known choices always retain their Japanese internal value;
                    // new visible labels include explanatory tone text and may not
                    // be written verbatim into ME. Unknown values pass through.
                    stored.Body=new MethodBody(stored);
                    var il=stored.Body.GetILProcessor();
                    il.Append(Instruction.Create(OpCodes.Ldarg_0));il.Append(Instruction.Create(OpCodes.Ldarg_1));
                    il.Append(Instruction.Create(OpCodes.Call,identity));il.Append(Instruction.Create(OpCodes.Ret));
                    stored.Body.MaxStackSize=2;
                }
                m.Write(output);
            }
        }
    }
    static void Verify(string original,string candidate,string output) {
        var reports=new List<object>();
        foreach(var filename in new[]{"Utage.dll","Assembly-CSharp.dll"}) {
            using(var a=Read(Path.Combine(original,filename)))
            using(var b=Read(Path.Combine(candidate,filename))) {
                var aa=Methods(a).ToDictionary(v=>v.FullName);var bb=Methods(b).ToDictionary(v=>v.FullName);
                var allowed=filename=="Utage.dll"?new[]{"CrownChineseBuildAliases","CrownChineseDisplayParameter"}:new[]{"CrownChineseChoiceStoredValue"};
                var changed=new List<string>();
                foreach(var p in aa) {
                    if(Json.Serialize(Export(p.Value))==Json.Serialize(Export(bb[p.Key])))continue;
                    if(!allowed.Contains(p.Value.Name))throw new Exception("Unintended method change "+p.Key);
                    changed.Add(p.Key);
                }
                if(changed.Count!=allowed.Length)throw new Exception("Unexpected changed method count");
                var added=bb.Keys.Except(aa.Keys).ToArray();
                if(added.Length!=(filename=="Utage.dll"?1:0)||added.Any(v=>!v.Contains("::CrownChineseFirstPerson(")))throw new Exception("Unexpected helper");
                var export=changed.Concat(added).Concat(bb.Values.Where(v=>new[]{"CrownChineseChoiceIdentity","CrownChineseBuildChoiceSources"}.Contains(v.Name)).Select(v=>v.FullName)).Distinct().Select(n=>Export(bb[n]));
                reports.Add(new{filename,runtime_tested=false,target_code_executed=false,unchanged_v4_methods=aa.Count-changed.Count,
                    changed_methods=changed,added_methods=added,methods=export.ToArray()});
            }
        }
        File.WriteAllText(output,Json.Serialize(reports),new System.Text.UTF8Encoding(false));
        Console.WriteLine("First-person scope verified: two display helpers and one stored-choice helper.");
    }
    public static void Main(string[] args) {
        if(args[0]=="build")Build(Json.Deserialize<FirstPersonConfig>(File.ReadAllText(args[1],System.Text.Encoding.UTF8)));
        else if(args[0]=="verify")Verify(args[1],args[2],args[3]);
        else throw new Exception("Expected build or verify");
    }
}
