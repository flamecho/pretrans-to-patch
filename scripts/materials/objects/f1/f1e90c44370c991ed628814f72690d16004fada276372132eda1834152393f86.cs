// Apply to the frozen v7 DLL only. Read/rewrite metadata, never execute game code.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using Mono.Cecil;
using Mono.Cecil.Cil;

public class ChoiceConfig {
    public string input;
    public string output;
    public Dictionary<string,string> sources;
    public Dictionary<string,string> dynamic_names;
}

public static class PatchChoiceFlow {
    static JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength=Int32.MaxValue };
    static MethodDefinition Add(TypeDefinition type, string name, TypeReference result, params TypeReference[] args) {
        var method=new MethodDefinition(name,MethodAttributes.Public|MethodAttributes.Static|MethodAttributes.HideBySig,result);
        for(int n=0;n<args.Length;n++)method.Parameters.Add(new ParameterDefinition("arg"+n,ParameterAttributes.None,args[n]));
        type.Methods.Add(method);return method;
    }
    static void InsertAfter(ILProcessor il, Instruction anchor, params Instruction[] code) {
        for(int n=code.Length-1;n>=0;n--)il.InsertAfter(anchor,code[n]);
    }
    public static void Main(string[] args) {
        var c=Json.Deserialize<ChoiceConfig>(File.ReadAllText(args[0],System.Text.Encoding.UTF8));
        if(File.Exists(c.output))throw new Exception("Preserve previous candidate: "+c.output);
        using(var m=ModuleDefinition.ReadModule(c.input)) {
            var text=m.Types.Single(t=>t.FullName=="Utage.TextGet");
            var select=m.Types.Single(t=>t.FullName=="Utage.AdvCommandEXSelection").Methods.Single(v=>v.Name=="DoCommand");
            var fn=select.DeclaringType.Fields.Single(f=>f.Name=="fn");
            var dictType=m.ImportReference(typeof(Dictionary<string,string>));
            var field=new FieldDefinition("CrownChineseChoiceSources",FieldAttributes.Private|FieldAttributes.Static,dictType);
            text.Fields.Add(field);
            var make=Add(text,"CrownChineseBuildChoiceSources",dictType);
            var il=make.Body.GetILProcessor();
            var ctor=m.ImportReference(typeof(Dictionary<string,string>).GetConstructor(Type.EmptyTypes));
            var add=m.ImportReference(typeof(Dictionary<string,string>).GetMethod("Add"));
            il.Append(Instruction.Create(OpCodes.Newobj,ctor));
            var map=new Dictionary<string,string>(c.sources);
            foreach(var pair in c.dynamic_names)map.Add("@name:"+pair.Key,pair.Value);
            foreach(var pair in map.OrderBy(p=>p.Key,StringComparer.Ordinal)) {
                il.Append(Instruction.Create(OpCodes.Dup));il.Append(Instruction.Create(OpCodes.Ldstr,pair.Key));
                il.Append(Instruction.Create(OpCodes.Ldstr,pair.Value));il.Append(Instruction.Create(OpCodes.Callvirt,add));
            }
            il.Append(Instruction.Create(OpCodes.Ret));make.Body.MaxStackSize=4;

            // First argument is the stable SelectTbl row key, never the translated label.
            // Explicit targets and explicit av values do not call this method.
            var identity=Add(text,"CrownChineseChoiceIdentity",m.TypeSystem.String,m.TypeSystem.String,m.TypeSystem.String);
            identity.Body.InitLocals=true;identity.Body.Variables.Add(new VariableDefinition(m.TypeSystem.String));
            identity.Body.Variables.Add(new VariableDefinition(m.TypeSystem.String));
            il=identity.Body.GetILProcessor();
            var raw=Instruction.Create(OpCodes.Ldarg_1);
            var loaded=Instruction.Create(OpCodes.Ldsfld,field);
            var fixedText=Instruction.Create(OpCodes.Ldloc_0);
            var tryGet=m.ImportReference(typeof(Dictionary<string,string>).GetMethod("TryGetValue"));
            il.Append(Instruction.Create(OpCodes.Ldarg_0));il.Append(Instruction.Create(OpCodes.Brfalse,raw));
            il.Append(Instruction.Create(OpCodes.Ldsfld,field));il.Append(Instruction.Create(OpCodes.Brtrue,loaded));
            il.Append(Instruction.Create(OpCodes.Call,make));il.Append(Instruction.Create(OpCodes.Stsfld,field));
            il.Append(loaded);il.Append(Instruction.Create(OpCodes.Ldarg_0));
            il.Append(Instruction.Create(OpCodes.Ldloca_S,identity.Body.Variables[0]));
            il.Append(Instruction.Create(OpCodes.Callvirt,tryGet));il.Append(Instruction.Create(OpCodes.Brfalse,raw));
            il.Append(Instruction.Create(OpCodes.Ldloc_0));il.Append(Instruction.Create(OpCodes.Ldstr,"●"));
            il.Append(Instruction.Create(OpCodes.Callvirt,m.ImportReference(typeof(string).GetMethod("StartsWith",new Type[]{typeof(string)}))));
            il.Append(Instruction.Create(OpCodes.Brfalse,fixedText));
            il.Append(Instruction.Create(OpCodes.Ldsfld,field));il.Append(Instruction.Create(OpCodes.Ldstr,"@name:"));
            il.Append(Instruction.Create(OpCodes.Ldarg_1));
            il.Append(Instruction.Create(OpCodes.Call,m.ImportReference(typeof(string).GetMethod("Concat",new Type[]{typeof(string),typeof(string)}))));
            il.Append(Instruction.Create(OpCodes.Ldloca_S,identity.Body.Variables[1]));
            il.Append(Instruction.Create(OpCodes.Callvirt,tryGet));il.Append(Instruction.Create(OpCodes.Brfalse,raw));
            il.Append(Instruction.Create(OpCodes.Ldloc_1));il.Append(Instruction.Create(OpCodes.Ret));
            il.Append(fixedText);il.Append(Instruction.Create(OpCodes.Ret));
            il.Append(raw);il.Append(Instruction.Create(OpCodes.Ret));identity.Body.MaxStackSize=4;

            var stored=Add(text,"CrownChineseChoiceStoredValue",m.TypeSystem.String,m.TypeSystem.String,m.TypeSystem.String,m.TypeSystem.String);
            il=stored.Body.GetILProcessor();var keep=Instruction.Create(OpCodes.Ldarg_1);
            il.Append(Instruction.Create(OpCodes.Ldarg_2));il.Append(Instruction.Create(OpCodes.Ldstr,"ME"));
            il.Append(Instruction.Create(OpCodes.Call,m.ImportReference(typeof(string).GetMethod("Equals",new Type[]{typeof(string),typeof(string)}))));
            il.Append(Instruction.Create(OpCodes.Brtrue,keep));
            il.Append(Instruction.Create(OpCodes.Ldarg_0));il.Append(Instruction.Create(OpCodes.Ldarg_1));
            il.Append(Instruction.Create(OpCodes.Call,identity));il.Append(Instruction.Create(OpCodes.Ret));
            il.Append(keep);il.Append(Instruction.Create(OpCodes.Ret));stored.Body.MaxStackSize=2;

            // Locate the actual two fallback dataflow points by surrounding IL;
            // method tokens and byte offsets can change after the v7 transformation.
            var code=select.Body.Instructions;
            var targetLoads=code.Where(i=>i.OpCode==OpCodes.Ldloc_2 && i.Next.OpCode==OpCodes.Stelem_Ref &&
                i.Next.Next.OpCode==OpCodes.Call && ((MethodReference)i.Next.Next.Operand).Name=="Concat").ToArray();
            if(targetLoads.Length!=1)throw new Exception("Ambiguous default jump construction");
            var target=targetLoads.Single();target.OpCode=OpCodes.Ldarg_0;
            il=select.Body.GetILProcessor();
            InsertAfter(il,target,Instruction.Create(OpCodes.Ldfld,fn),Instruction.Create(OpCodes.Ldloc_2),Instruction.Create(OpCodes.Call,identity));
            var avLoads=code.Where(i=>i.OpCode==OpCodes.Ldloc_2 && i.Next.OpCode==OpCodes.Stloc_S &&
                ((VariableDefinition)i.Next.Operand).Index==5).ToArray();
            if(avLoads.Length!=1)throw new Exception("Ambiguous default selected value construction");
            var av=avLoads.Single();av.OpCode=OpCodes.Ldarg_0;
            InsertAfter(il,av,Instruction.Create(OpCodes.Ldfld,fn),Instruction.Create(OpCodes.Ldloc_2),
                Instruction.Create(OpCodes.Ldloc_S,select.Body.Variables[4]),Instruction.Create(OpCodes.Call,stored));
            select.Body.MaxStackSize=Math.Max(8,select.Body.MaxStackSize);
            Directory.CreateDirectory(Path.GetDirectoryName(c.output));m.Write(c.output);
            File.WriteAllText(c.output+".choice-audit.json",Json.Serialize(new {
                input=c.input,output=c.output,source_rows=c.sources.Count,dynamic_name_aliases=c.dynamic_names.Count,
                changed_existing_method=select.FullName,added_methods=new[]{make.FullName,identity.FullName,stored.FullName},
                patch_points=new[]{"default jump target text","default selected assignment value"},
                display_fields_changed=false,resource_files_changed=false,runtime_tested=false,target_code_executed=false
            }),new System.Text.UTF8Encoding(false));
            Console.WriteLine("Choice identity repair saved; source rows "+c.sources.Count);
        }
    }
}
