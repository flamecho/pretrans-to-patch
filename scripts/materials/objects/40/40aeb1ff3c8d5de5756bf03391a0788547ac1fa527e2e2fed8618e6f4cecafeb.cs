// Compare saved DLLs and export actual IL for a separate CPU model. No reflection load.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class VerifyChoiceFlow {
    static JavaScriptSerializer Json=new JavaScriptSerializer { MaxJsonLength=Int32.MaxValue };
    static IEnumerable<TypeDefinition> Types(TypeDefinition t) {
        yield return t;foreach(var n in t.NestedTypes)foreach(var v in Types(n))yield return v;
    }
    static IEnumerable<MethodDefinition> Methods(ModuleDefinition m) {
        return m.Types.SelectMany(t=>Types(t)).SelectMany(t=>t.Methods);
    }
    static object Export(MethodDefinition m) {
        var code=m.Body.Instructions;
        return new {name=m.FullName,locals=m.Body.Variables.Select(v=>v.VariableType.FullName).ToArray(),
            instructions=code.Select(i=> {
                object value=i.Operand;
                if(value is Instruction)value=code.IndexOf((Instruction)value);
                else if(value is Instruction[])value=((Instruction[])value).Select(v=>code.IndexOf(v)).ToArray();
                else if(value is VariableDefinition)value=((VariableDefinition)value).Index;
                else if(value is ParameterDefinition)value=((ParameterDefinition)value).Index+(m.HasThis?1:0);
                else if(value is MethodReference) {
                    var call=(MethodReference)value;
                    value=new {method=call.FullName,owner=call.DeclaringType.FullName,name=call.Name,
                        args=call.Parameters.Count,has_this=call.HasThis,returns=call.ReturnType.FullName};
                } else if(value is FieldReference)value=((FieldReference)value).FullName;
                else if(value is TypeReference)value=((TypeReference)value).FullName;
                return new {op=i.OpCode.Name,value=value};
            }).ToArray()};
    }
    static string Canonical(MethodDefinition m) {
        return m.HasBody?Json.Serialize(Export(m)):"no body";
    }
    public static void Main(string[] args) {
        using(var source=ModuleDefinition.ReadModule(args[0]))
        using(var before=ModuleDefinition.ReadModule(args[1]))
        using(var after=ModuleDefinition.ReadModule(args[2])) {
            var a=Methods(before).ToDictionary(m=>m.FullName);
            var b=Methods(after).ToDictionary(m=>m.FullName);
            var selected=a.Values.Single(m=>m.DeclaringType.FullName=="Utage.AdvCommandEXSelection"&&m.Name=="DoCommand");
            foreach(var pair in a)
                if(pair.Key!=selected.FullName && Canonical(pair.Value)!=Canonical(b[pair.Key]))
                    throw new Exception("Unexpected change from frozen v7: "+pair.Key);
            var added=b.Keys.Except(a.Keys).ToArray();
            if(added.Length!=3 || added.Any(n=>!n.Contains("CrownChinese")))throw new Exception("Unexpected additions");
            var report=new {runtime_tested=false,target_code_executed=false,
                unchanged_v7_methods=a.Count-1,changed_existing_method=selected.FullName,
                source=Export(Methods(source).Single(m=>m.FullName==selected.FullName)),
                broken=Export(selected),repaired=Export(b[selected.FullName]),
                helpers=added.Select(n=>Export(b[n])).ToArray()};
            File.WriteAllText(args[3],Json.Serialize(report),new System.Text.UTF8Encoding(false));
            Console.WriteLine("Frozen v7 methods unchanged except EXSelect: "+(a.Count-1));
        }
    }
}
