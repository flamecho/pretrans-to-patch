using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class VerifyNameMenu {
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
                object v=i.Operand;
                if(v is Instruction)v=code.IndexOf((Instruction)v);
                else if(v is Instruction[])v=((Instruction[])v).Select(x=>code.IndexOf(x)).ToArray();
                else if(v is VariableDefinition)v=((VariableDefinition)v).Index;
                else if(v is ParameterDefinition)v=((ParameterDefinition)v).Index+(m.HasThis?1:0);
                else if(v is MethodReference) {
                    var call=(MethodReference)v;v=new {method=call.FullName,owner=call.DeclaringType.FullName,
                        name=call.Name,args=call.Parameters.Count,has_this=call.HasThis,returns=call.ReturnType.FullName};
                } else if(v is FieldReference)v=((FieldReference)v).FullName;
                else if(v is TypeReference)v=((TypeReference)v).FullName;
                return new {op=i.OpCode.Name,value=v};
            }).ToArray()};
    }
    public static void Main(string[] args) {
        using(var before=ModuleDefinition.ReadModule(args[0]))
        using(var after=ModuleDefinition.ReadModule(args[1]))
        using(var utage=ModuleDefinition.ReadModule(args[2])) {
            var a=Methods(before).ToDictionary(m=>m.FullName);
            var b=Methods(after).ToDictionary(m=>m.FullName);
            var changed=a.Values.Where(m=>m.DeclaringType.FullName=="inputPanelSet"&&
                (m.Name=="OnEnable"||m.Name=="jumpSet")).Select(m=>m.FullName).ToArray();
            if(changed.Length!=2)throw new Exception("Unproved target set");
            foreach(var pair in a)
                if(!changed.Contains(pair.Key)&&pair.Value.HasBody&&Json.Serialize(Export(pair.Value))!=Json.Serialize(Export(b[pair.Key])))
                    throw new Exception("Unexpected change from v2: "+pair.Key);
            var added=b.Keys.Except(a.Keys).ToArray();
            if(added.Length!=1||!added[0].Contains("::CrownChineseDefaultInputName("))throw new Exception("Unexpected helper set");
            var support=Methods(utage).Where(m=>m.DeclaringType.FullName=="Utage.AdvUiManager"&&
                new[]{"ShowMenuButton","HideMenuButton","get_IsHideMenuButton","set_IsHideMenuButton","get_IsShowingMenuButton"}.Contains(m.Name));
            File.WriteAllText(args[3],Json.Serialize(new {
                runtime_tested=false,target_code_executed=false,unchanged_v2_methods=a.Count-2,
                changed_existing_methods=changed,before=changed.Select(n=>Export(a[n])).ToArray(),
                after=changed.Select(n=>Export(b[n])).ToArray(),helpers=added.Select(n=>Export(b[n])).ToArray(),
                native_ui_support=support.Select(m=>Export(m)).ToArray()
            }),new System.Text.UTF8Encoding(false));
            Console.WriteLine("Name/menu scope verified; other v2 methods identical: "+(a.Count-2));
        }
    }
}
