// Rewrite only translated values in the existing display-alias dictionary.
// Raw Japanese lookup keys, choice identities, and all other IL stay intact.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class PatchNameSeparator {
    static JavaScriptSerializer Json=new JavaScriptSerializer { MaxJsonLength=Int32.MaxValue };
    static ModuleDefinition Read(string path) {
        var resolver=new DefaultAssemblyResolver();
        resolver.AddSearchDirectory(Path.GetDirectoryName(path));
        resolver.AddSearchDirectory(Path.Combine(Directory.GetCurrentDirectory(),"source","The_Hand_of_the_Crownbearer_Data","Managed"));
        return ModuleDefinition.ReadModule(path,new ReaderParameters {AssemblyResolver=resolver,ReadingMode=ReadingMode.Immediate});
    }
    static IEnumerable<TypeDefinition> Types(TypeDefinition t) {
        yield return t;foreach(var n in t.NestedTypes)foreach(var child in Types(n))yield return child;
    }
    static IEnumerable<MethodDefinition> Methods(ModuleDefinition m) {
        return m.Types.SelectMany(t=>Types(t)).SelectMany(t=>t.Methods);
    }
    static string Canonical(MethodDefinition m) {
        if(!m.HasBody)return "no body";
        var code=m.Body.Instructions;
        Func<Instruction,int> index=i=>i==null?-1:code.IndexOf(i);
        return String.Join("\n",code.Select(i=> {
            string value=i.Operand==null?"":i.Operand.ToString();
            if(i.Operand is Instruction)value="branch:"+index((Instruction)i.Operand);
            else if(i.Operand is Instruction[])value="switch:"+String.Join(",",((Instruction[])i.Operand).Select(v=>index(v).ToString()).ToArray());
            else if(i.Operand is VariableDefinition)value="local:"+((VariableDefinition)i.Operand).Index;
            else if(i.Operand is ParameterDefinition)value="arg:"+((ParameterDefinition)i.Operand).Index;
            return i.OpCode.Name+" "+value;
        }).Concat(m.Body.ExceptionHandlers.Select(e=>"EH "+e.HandlerType+":"+index(e.TryStart)+":"+index(e.TryEnd)+":"+index(e.HandlerStart)+":"+index(e.HandlerEnd)+":"+e.CatchType))
        .Concat(m.Body.Variables.Select(v=>"LOCAL "+v.VariableType.FullName))
        .Concat(new[]{"INIT "+m.Body.InitLocals}).ToArray());
    }
    public static void Main(string[] args) {
        if(args[0]=="build") {
            if(File.Exists(args[2]))throw new Exception("Preserve candidate");
            using(var m=Read(args[1])) {
                var method=Methods(m).Single(v=>v.Name=="CrownChineseBuildAliases");
                var strings=method.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ldstr).ToArray();
                if(strings.Length%2!=0)throw new Exception("Unproven alias key/value pairs");
                int changed=0;
                for(int n=1;n<strings.Length;n+=2) {
                    string value=(string)strings[n].Operand;
                    if(value.Contains("＝")) {strings[n].Operand=value.Replace("＝","·");changed++;}
                }
                if(changed!=12)throw new Exception("Unexpected alias value count: "+changed);
                Directory.CreateDirectory(Path.GetDirectoryName(args[2]));m.Write(args[2]);
                Console.WriteLine("Changed translated display alias values: "+changed);
            }
        } else if(args[0]=="verify") {
            using(var a=Read(args[1]))
            using(var b=Read(args[2])) {
                var aa=Methods(a).ToDictionary(m=>m.FullName);
                var bb=Methods(b).ToDictionary(m=>m.FullName);
                if(!aa.Keys.OrderBy(v=>v).SequenceEqual(bb.Keys.OrderBy(v=>v)))throw new Exception("Method set changed");
                var target=aa.Values.Single(m=>m.Name=="CrownChineseBuildAliases");
                foreach(var pair in aa)
                    if(pair.Key!=target.FullName&&Canonical(pair.Value)!=Canonical(bb[pair.Key]))
                        throw new Exception("Unexpected method change: "+pair.Key);
                var source=target.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ldstr).ToArray();
                var dest=bb[target.FullName].Body.Instructions.Where(i=>i.OpCode==OpCodes.Ldstr).ToArray();
                if(source.Length!=dest.Length)throw new Exception("Alias count changed");
                var edits=new List<object>();
                for(int n=0;n<source.Length;n++) {
                    string before=(string)source[n].Operand,after=(string)dest[n].Operand;
                    string expected=n%2==1?before.Replace("＝","·"):before;
                    if(after!=expected)throw new Exception("Unintended alias edit");
                    if(before!=after)edits.Add(new{pair=n/2,source_key=(string)source[n-1].Operand,before,after});
                    dest[n].Operand=before;
                }
                if(edits.Count!=12||Canonical(target)!=Canonical(bb[target.FullName]))throw new Exception("Alias method changed outside allowed constants");
                File.WriteAllText(args[3],Json.Serialize(new{all_checks_passed=true,runtime_tested=false,
                    target_code_executed=false,unchanged_v3_methods=aa.Count-1,
                    changed_method=target.FullName,translated_value_edits=edits,
                    raw_source_keys_preserved=true,other_il_preserved=true}),new System.Text.UTF8Encoding(false));
                Console.WriteLine("Alias-only IL verification passed; other methods identical: "+(aa.Count-1));
            }
        } else throw new Exception("Expected build or verify");
    }
}
