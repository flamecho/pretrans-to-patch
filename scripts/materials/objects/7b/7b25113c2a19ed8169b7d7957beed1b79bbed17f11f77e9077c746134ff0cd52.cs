// Static metadata rewrite of the v2 patch. Never load target code for execution.
using System;
using System.IO;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class PatchNameMenu {
    public static void Main(string[] args) {
        if(File.Exists(args[2]))throw new Exception("Preserve previous candidate: "+args[2]);
        using(var game=ModuleDefinition.ReadModule(args[0]))
        using(var utage=ModuleDefinition.ReadModule(args[1])) {
            var panel=game.Types.Single(t=>t.FullName=="inputPanelSet");
            var on=panel.Methods.Single(m=>m.Name=="OnEnable");
            var exit=panel.Methods.Single(m=>m.Name=="jumpSet");
            var normalize=new MethodDefinition("CrownChineseDefaultInputName",
                MethodAttributes.Public|MethodAttributes.Static|MethodAttributes.HideBySig,game.TypeSystem.String);
            normalize.Parameters.Add(new ParameterDefinition("value",ParameterAttributes.None,game.TypeSystem.String));
            panel.Methods.Add(normalize);
            var il=normalize.Body.GetILProcessor();
            var raw=Instruction.Create(OpCodes.Ldarg_0);
            il.Append(Instruction.Create(OpCodes.Ldarg_0));
            il.Append(Instruction.Create(OpCodes.Ldstr,"レハト"));
            il.Append(Instruction.Create(OpCodes.Call,game.ImportReference(typeof(string).GetMethod("Equals",new Type[]{typeof(string),typeof(string)}))));
            il.Append(Instruction.Create(OpCodes.Brfalse,raw));
            il.Append(Instruction.Create(OpCodes.Ldstr,"雷哈特"));
            il.Append(Instruction.Create(OpCodes.Ret));
            il.Append(raw);il.Append(Instruction.Create(OpCodes.Ret));normalize.Body.MaxStackSize=2;

            // This read is specifically PlayerSystemName; unrelated custom text
            // and other parameter consumers are not localized here.
            if(on.Body.Instructions.Count(i=>i.OpCode==OpCodes.Ldstr&&(string)i.Operand=="PlayerSystemName")!=1)
                throw new Exception("Unproven name initializer");
            var store=on.Body.Instructions.Single(i=>i.OpCode==OpCodes.Stfld &&
                ((FieldReference)i.Operand).Name=="allnameText");
            if(store.Previous.OpCode!=OpCodes.Castclass)throw new Exception("Unexpected initializer flow");
            on.Body.GetILProcessor().InsertBefore(store,Instruction.Create(OpCodes.Call,normalize));

            // The source Op script hides the menu at row122 and restores it only
            // at row480. Restore it when the name panel exits; later native Hide
            // commands and normal message/selection/status visibility still apply.
            var ret=exit.Body.Instructions.Last();
            if(ret.OpCode!=OpCodes.Ret)throw new Exception("Unexpected exit return");
            if(exit.Body.Instructions.Count(i=>i.Operand is MethodReference &&
                ((MethodReference)i.Operand).Name=="TrySetParameter")!=1)
                throw new Exception("Unproved inputTime completion");
            var engine=panel.Fields.Single(f=>f.Name=="engine");
            var ui=utage.Types.Single(t=>t.FullName=="Utage.AdvEngine").Methods.Single(m=>m.Name=="get_UiManager");
            var show=utage.Types.Single(t=>t.FullName=="Utage.AdvUiManager").Methods.Single(m=>m.Name=="ShowMenuButton");
            il=exit.Body.GetILProcessor();
            ret.OpCode=OpCodes.Ldarg_0;
            il.Append(Instruction.Create(OpCodes.Ldfld,engine));
            il.Append(Instruction.Create(OpCodes.Callvirt,game.ImportReference(ui)));
            il.Append(Instruction.Create(OpCodes.Callvirt,game.ImportReference(show)));
            il.Append(Instruction.Create(OpCodes.Ret));exit.Body.MaxStackSize=Math.Max(exit.Body.MaxStackSize,3);
            Directory.CreateDirectory(Path.GetDirectoryName(args[2]));game.Write(args[2]);
            Console.WriteLine("Default name and name-panel menu exit rewritten; no target code execution.");
        }
    }
}
