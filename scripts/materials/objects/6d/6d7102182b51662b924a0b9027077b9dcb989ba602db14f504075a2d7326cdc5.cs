// Exact original default-name normalization at the actual name-panel entry.
using System;
using System.IO;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class PatchDefaultName {
    public static void Main(string[] args) {
        if(File.Exists(args[1]))throw new Exception("Preserve previous candidate");
        using(var game=ModuleDefinition.ReadModule(args[0])) {
            var panel=game.Types.Single(t=>t.FullName=="inputPanelSet");
            var on=panel.Methods.Single(m=>m.Name=="OnEnable");
            var helper=new MethodDefinition("CrownChineseDefaultInputName",
                MethodAttributes.Public|MethodAttributes.Static|MethodAttributes.HideBySig,game.TypeSystem.String);
            helper.Parameters.Add(new ParameterDefinition("value",ParameterAttributes.None,game.TypeSystem.String));
            panel.Methods.Add(helper);
            var il=helper.Body.GetILProcessor();
            var raw=Instruction.Create(OpCodes.Ldarg_0);
            il.Append(Instruction.Create(OpCodes.Ldarg_0));
            il.Append(Instruction.Create(OpCodes.Ldstr,"レハト"));
            il.Append(Instruction.Create(OpCodes.Call,game.ImportReference(typeof(string).GetMethod("Equals",new Type[]{typeof(string),typeof(string)}))));
            il.Append(Instruction.Create(OpCodes.Brfalse,raw));
            il.Append(Instruction.Create(OpCodes.Ldstr,"雷哈特"));
            il.Append(Instruction.Create(OpCodes.Ret));
            il.Append(raw);il.Append(Instruction.Create(OpCodes.Ret));helper.Body.MaxStackSize=2;
            if(on.Body.Instructions.Count(i=>i.OpCode==OpCodes.Ldstr&&(string)i.Operand=="PlayerSystemName")!=1)
                throw new Exception("Unproven default-name read");
            var store=on.Body.Instructions.Single(i=>i.OpCode==OpCodes.Stfld&&((FieldReference)i.Operand).Name=="allnameText");
            if(store.Previous.OpCode!=OpCodes.Castclass)throw new Exception("Unexpected name entry dataflow");
            on.Body.GetILProcessor().InsertBefore(store,Instruction.Create(OpCodes.Call,helper));
            Directory.CreateDirectory(Path.GetDirectoryName(args[1]));game.Write(args[1]);
            Console.WriteLine("Default-name entry normalized; original menu methods unchanged.");
        }
    }
}
