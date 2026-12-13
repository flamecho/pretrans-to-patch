// Static Mono.Cecil transformation. No target assembly is loaded or executed.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using Mono.Cecil;
using Mono.Cecil.Cil;

public class LiteralEdit {
    public string assembly;
    public int rid;
    public string source;
    public string target;
}
public class Config {
    public string input;
    public string output;
    public Dictionary<string,string> names;
    public Dictionary<string,string> aliases;
    public List<LiteralEdit> literals;
    public List<string> display_fields;
}

public static class PatchManaged {
    static JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = Int32.MaxValue };

    static IEnumerable<TypeDefinition> Types(ModuleDefinition module) {
        foreach (var type in module.Types)
            foreach (var child in Types(type)) yield return child;
    }
    static IEnumerable<TypeDefinition> Types(TypeDefinition type) {
        yield return type;
        foreach (var nested in type.NestedTypes)
            foreach (var child in Types(nested)) yield return child;
    }
    static MethodDefinition Method(ModuleDefinition module, int rid) {
        return Types(module).SelectMany(t => t.Methods).Single(m => m.MetadataToken.ToInt32() == (0x06000000 | rid));
    }
    static string Canonical(MethodDefinition method) {
        if (!method.HasBody) return "no body";
        var list = method.Body.Instructions;
        Func<Instruction,int> position = i => i == null ? -1 : list.IndexOf(i);
        var lines = list.Select(i => {
            string operand;
            if (i.Operand is Instruction) operand = "branch:" + position((Instruction)i.Operand);
            else if (i.Operand is Instruction[]) operand = "switch:" + String.Join(",", ((Instruction[])i.Operand).Select(v => position(v).ToString()).ToArray());
            else if (i.Operand is VariableDefinition) operand = "local:" + ((VariableDefinition)i.Operand).Index;
            else if (i.Operand is ParameterDefinition) operand = "arg:" + ((ParameterDefinition)i.Operand).Index;
            else operand = i.Operand == null ? "" : i.Operand.ToString();
            return i.OpCode.Name + " " + operand;
        }).ToList();
        foreach (var eh in method.Body.ExceptionHandlers)
            lines.Add("EH " + eh.HandlerType + " " + position(eh.TryStart) + ":" + position(eh.TryEnd)
                      + " " + position(eh.HandlerStart) + ":" + position(eh.HandlerEnd) + " " + eh.CatchType);
        lines.Add("LOCALS " + String.Join(",", method.Body.Variables.Select(v => v.VariableType.FullName).ToArray()));
        lines.Add("INIT " + method.Body.InitLocals);
        return String.Join("\n", lines.ToArray());
    }
    static Dictionary<string,string> Snapshot(ModuleDefinition module) {
        return Types(module).SelectMany(t => t.Methods).ToDictionary(m => m.FullName, m => Canonical(m));
    }
    static void Save(ModuleDefinition module, string path, Dictionary<string,string> before, HashSet<string> changed) {
        if (File.Exists(path)) throw new Exception("Keep prior managed candidate: " + path);
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        module.Write(path);
        using (var reopened = ModuleDefinition.ReadModule(path)) {
            var after = Snapshot(reopened);
            foreach (var pair in before)
                if (!changed.Contains(pair.Key) && (!after.ContainsKey(pair.Key) || after[pair.Key] != pair.Value))
                    throw new Exception("Unintended method change: " + pair.Key);
            File.WriteAllText(path + ".audit.json", Json.Serialize(new {
                methods_before = before.Count, methods_after = after.Count,
                modified_methods = changed.OrderBy(s => s).ToArray(),
                unchanged_methods_verified = before.Keys.Count(k => !changed.Contains(k)),
                runtime_tested = false, source_code_executed = false,
                before = before, after = after
            }), new System.Text.UTF8Encoding(false));
        }
    }
    static void ReturnCall(MethodDefinition method, MethodReference call) {
        var ret = method.Body.Instructions.Last();
        if (ret.OpCode != OpCodes.Ret) throw new Exception("Expected final return: " + method.FullName);
        ret.OpCode = OpCodes.Call;
        ret.Operand = call;
        method.Body.GetILProcessor().Append(Instruction.Create(OpCodes.Ret));
        method.Body.MaxStackSize = Math.Max(3, method.Body.MaxStackSize);
    }
    static MethodDefinition AddStatic(TypeDefinition type, string name, TypeReference result, params TypeReference[] args) {
        if (type.Methods.Any(m => m.Name == name)) throw new Exception("Helper already exists: " + name);
        var method = new MethodDefinition(name, MethodAttributes.Public | MethodAttributes.Static | MethodAttributes.HideBySig, result);
        for (int i=0; i<args.Length; i++) method.Parameters.Add(new ParameterDefinition("arg" + i, ParameterAttributes.None, args[i]));
        type.Methods.Add(method);
        return method;
    }
    public static void Main(string[] args) {
        var config = Json.Deserialize<Config>(File.ReadAllText(args[0], System.Text.Encoding.UTF8));
        var resolver = new DefaultAssemblyResolver();
        resolver.AddSearchDirectory(config.input);
        var parameters = new ReaderParameters { AssemblyResolver = resolver, ReadingMode = ReadingMode.Immediate };
        using (var utage = ModuleDefinition.ReadModule(Path.Combine(config.input, "Utage.dll"), parameters))
        using (var game = ModuleDefinition.ReadModule(Path.Combine(config.input, "Assembly-CSharp.dll"), parameters)) {
            var originalUtage = Snapshot(utage);
            var originalGame = Snapshot(game);
            var changedUtage = new HashSet<string>();
            var changedGame = new HashSet<string>();
            var ui = Types(utage).Single(t => t.FullName == "Utage.TextGetUI");
            var language = Types(utage).Single(t => t.FullName == "Utage.LanguageManagerBase");
            var getInstance = language.Methods.Single(m => m.Name == "get_Instance");
            var localize = language.Methods.Single(m => m.Name == "LocalizeText" && m.Parameters.Count == 1);
            var dictType = utage.ImportReference(typeof(Dictionary<string,string>));
            var dictField = new FieldDefinition("CrownChineseAliases", FieldAttributes.Private | FieldAttributes.Static, dictType);
            ui.Fields.Add(dictField);
            var makeMap = AddStatic(ui, "CrownChineseBuildAliases", dictType);
            var mi = makeMap.Body.GetILProcessor();
            var dictCtor = utage.ImportReference(typeof(Dictionary<string,string>).GetConstructor(Type.EmptyTypes));
            var dictAdd = utage.ImportReference(typeof(Dictionary<string,string>).GetMethod("Add"));
            mi.Append(Instruction.Create(OpCodes.Newobj, dictCtor));
            foreach (var pair in config.aliases.OrderBy(p => p.Key, StringComparer.Ordinal)) {
                mi.Append(Instruction.Create(OpCodes.Dup));
                mi.Append(Instruction.Create(OpCodes.Ldstr, pair.Key));
                mi.Append(Instruction.Create(OpCodes.Ldstr, pair.Value));
                mi.Append(Instruction.Create(OpCodes.Callvirt, dictAdd));
            }
            mi.Append(Instruction.Create(OpCodes.Ret));
            makeMap.Body.MaxStackSize = 4;
            var exact = AddStatic(ui, "CrownChineseExact", utage.TypeSystem.String, utage.TypeSystem.String);
            exact.Body.InitLocals = true;
            exact.Body.Variables.Add(new VariableDefinition(utage.TypeSystem.String));
            mi = exact.Body.GetILProcessor();
            var tryGet = utage.ImportReference(typeof(Dictionary<string,string>).GetMethod("TryGetValue"));
            var loaded = Instruction.Create(OpCodes.Ldsfld, dictField);
            var rawExact = Instruction.Create(OpCodes.Ldarg_0);
            mi.Append(Instruction.Create(OpCodes.Ldarg_0));
            mi.Append(Instruction.Create(OpCodes.Brfalse, rawExact));
            mi.Append(Instruction.Create(OpCodes.Ldsfld, dictField));
            mi.Append(Instruction.Create(OpCodes.Brtrue, loaded));
            mi.Append(Instruction.Create(OpCodes.Call, makeMap));
            mi.Append(Instruction.Create(OpCodes.Stsfld, dictField));
            mi.Append(loaded);
            mi.Append(Instruction.Create(OpCodes.Ldarg_0));
            mi.Append(Instruction.Create(OpCodes.Ldloca_S, exact.Body.Variables[0]));
            mi.Append(Instruction.Create(OpCodes.Callvirt, tryGet));
            mi.Append(Instruction.Create(OpCodes.Brfalse, rawExact));
            mi.Append(Instruction.Create(OpCodes.Ldloc_0));
            mi.Append(Instruction.Create(OpCodes.Ret));
            mi.Append(rawExact);
            mi.Append(Instruction.Create(OpCodes.Ret));
            ReturnCall(localize, exact);
            changedUtage.Add(localize.FullName);
            var value = AddStatic(ui, "CrownChineseDisplayValue", utage.TypeSystem.String, utage.TypeSystem.String);
            value.Body.InitLocals = true;
            value.Body.Variables.Add(new VariableDefinition(utage.TypeSystem.String));
            var il = value.Body.GetILProcessor();
            // Display fields may legitimately be null/empty; keep that behavior
            // before invoking the original language table or String.Replace.
            var beginDisplay = Instruction.Create(OpCodes.Call, getInstance);
            var isEmpty = utage.ImportReference(typeof(string).GetMethod("IsNullOrEmpty", new Type[]{typeof(string)}));
            il.Append(Instruction.Create(OpCodes.Ldarg_0));
            il.Append(Instruction.Create(OpCodes.Call, isEmpty));
            il.Append(Instruction.Create(OpCodes.Brfalse, beginDisplay));
            il.Append(Instruction.Create(OpCodes.Ldarg_0));
            il.Append(Instruction.Create(OpCodes.Ret));
            var nonnull = Instruction.Create(OpCodes.Ldarg_0);
            il.Append(beginDisplay);
            il.Append(Instruction.Create(OpCodes.Dup));
            il.Append(Instruction.Create(OpCodes.Brtrue, nonnull));
            il.Append(Instruction.Create(OpCodes.Pop));
            il.Append(Instruction.Create(OpCodes.Ldarg_0));
            il.Append(Instruction.Create(OpCodes.Ret));
            il.Append(nonnull);
            il.Append(Instruction.Create(OpCodes.Callvirt, localize));
            il.Append(Instruction.Create(OpCodes.Stloc_0));
            var replace = utage.ImportReference(typeof(string).GetMethod("Replace", new Type[]{typeof(string),typeof(string)}));
            foreach (var pair in config.names.OrderByDescending(p => p.Key.Length)) {
                // 声 is also ordinary Simplified Chinese. Exact labels are
                // handled by LocalizeText; replacing it inside 声音 would grow
                // the output on every display refresh.
                if (pair.Key == "声") continue;
                il.Append(Instruction.Create(OpCodes.Ldloc_0));
                il.Append(Instruction.Create(OpCodes.Ldstr, pair.Key));
                il.Append(Instruction.Create(OpCodes.Ldstr, pair.Value));
                il.Append(Instruction.Create(OpCodes.Callvirt, replace));
                il.Append(Instruction.Create(OpCodes.Stloc_0));
            }
            il.Append(Instruction.Create(OpCodes.Ldloc_0));
            il.Append(Instruction.Create(OpCodes.Ret));

            // TextGet.tbl's bool controls hidden-name masking; it is not proof
            // of display use. Target/fname/voice/flag/coordinates are raw keys.
            // Only independently inventoried visible table/column pairs localize.
            var tableValue = AddStatic(ui, "CrownChineseDisplayTable", utage.TypeSystem.String,
                utage.TypeSystem.String, utage.TypeSystem.String, utage.TypeSystem.String, utage.TypeSystem.Boolean);
            tableValue.Body.InitLocals = true;
            tableValue.Body.Variables.Add(new VariableDefinition(utage.TypeSystem.String));
            il=tableValue.Body.GetILProcessor();
            var tableRaw=Instruction.Create(OpCodes.Ldarg_0);
            var tableDisplay=Instruction.Create(OpCodes.Ldarg_0);
            il.Append(Instruction.Create(OpCodes.Ldarg_3));
            il.Append(Instruction.Create(OpCodes.Brfalse,tableRaw));
            il.Append(Instruction.Create(OpCodes.Ldarg_1));
            il.Append(Instruction.Create(OpCodes.Ldstr,"."));
            il.Append(Instruction.Create(OpCodes.Ldarg_2));
            il.Append(Instruction.Create(OpCodes.Call,utage.ImportReference(typeof(string).GetMethod("Concat",new Type[]{typeof(string),typeof(string),typeof(string)}))));
            il.Append(Instruction.Create(OpCodes.Stloc_0));
            var tableEqual=utage.ImportReference(typeof(string).GetMethod("Equals",new Type[]{typeof(string),typeof(string)}));
            foreach(var key in config.display_fields.OrderBy(k=>k,StringComparer.Ordinal)) {
                il.Append(Instruction.Create(OpCodes.Ldloc_0));
                il.Append(Instruction.Create(OpCodes.Ldstr,key));
                il.Append(Instruction.Create(OpCodes.Call,tableEqual));
                il.Append(Instruction.Create(OpCodes.Brtrue,tableDisplay));
            }
            il.Append(tableRaw);il.Append(Instruction.Create(OpCodes.Ret));
            il.Append(tableDisplay);il.Append(Instruction.Create(OpCodes.Call,value));il.Append(Instruction.Create(OpCodes.Ret));

            var param = AddStatic(ui, "CrownChineseDisplayParameter", utage.TypeSystem.String, utage.TypeSystem.String, utage.TypeSystem.String);
            il = param.Body.GetILProcessor();
            var raw = Instruction.Create(OpCodes.Ldarg_1);
            var equal = utage.ImportReference(typeof(string).GetMethod("Equals", new Type[]{typeof(string),typeof(string)}));
            foreach (var key in new string[]{"PlayerName","PlayerName_1","PlayerName_2","PlayerName_3","PlayerSystemName","ME","PlayerSystemME"}) {
                il.Append(Instruction.Create(OpCodes.Ldarg_0));
                il.Append(Instruction.Create(OpCodes.Ldstr, key));
                il.Append(Instruction.Create(OpCodes.Call, equal));
                il.Append(Instruction.Create(OpCodes.Brtrue, raw));
            }
            il.Append(Instruction.Create(OpCodes.Ldarg_1));
            il.Append(Instruction.Create(OpCodes.Call, value));
            il.Append(Instruction.Create(OpCodes.Ret));
            il.Append(raw);
            il.Append(Instruction.Create(OpCodes.Ret));

            var matches = AddStatic(ui, "CrownChineseMatchesName", utage.TypeSystem.Boolean, utage.TypeSystem.String, utage.TypeSystem.String);
            il = matches.Body.GetILProcessor();
            var yes = Instruction.Create(OpCodes.Ldc_I4_1);
            il.Append(Instruction.Create(OpCodes.Ldarg_0));
            il.Append(Instruction.Create(OpCodes.Ldarg_1));
            il.Append(Instruction.Create(OpCodes.Call, equal));
            il.Append(Instruction.Create(OpCodes.Brtrue, yes));
            il.Append(Instruction.Create(OpCodes.Ldarg_0));
            il.Append(Instruction.Create(OpCodes.Call, value));
            il.Append(Instruction.Create(OpCodes.Ldarg_1));
            il.Append(Instruction.Create(OpCodes.Call, value));
            il.Append(Instruction.Create(OpCodes.Call, equal));
            il.Append(Instruction.Create(OpCodes.Ret));
            il.Append(yes);
            il.Append(Instruction.Create(OpCodes.Ret));

            var tableUI = Method(utage, 7218);
            var tableRet=tableUI.Body.Instructions.Last();
            if(tableRet.OpCode!=OpCodes.Ret)throw new Exception("Unexpected UI table return");
            tableRet.OpCode=OpCodes.Ldarg_1;
            il=tableUI.Body.GetILProcessor();
            il.Append(Instruction.Create(OpCodes.Ldarg_3));
            il.Append(Instruction.Create(OpCodes.Ldc_I4_1));
            il.Append(Instruction.Create(OpCodes.Call,tableValue));
            il.Append(Instruction.Create(OpCodes.Ret));
            changedUtage.Add(tableUI.FullName);
            var parser = Method(utage, 5394);
            var expression = parser.Body.Instructions.Single(i => i.Operand is MethodReference && ((MethodReference)i.Operand).Name == "ExpressionToString");
            var store = expression.Next;
            if (store.OpCode != OpCodes.Stloc_0) throw new Exception("Unproved param parser local");
            il = parser.Body.GetILProcessor();
            var patch = new Instruction[] {Instruction.Create(OpCodes.Ldarg_1), Instruction.Create(OpCodes.Ldloc_0), Instruction.Create(OpCodes.Call, param), Instruction.Create(OpCodes.Stloc_0)};
            for (int i=patch.Length-1; i>=0; i--) il.InsertAfter(store, patch[i]);
            changedUtage.Add(parser.FullName);

            foreach (var module in new ModuleDefinition[]{utage, game}) {
                var displayParam = Method(module, module == utage ? 7219 : 797);
                var local = new VariableDefinition(module.TypeSystem.String);
                displayParam.Body.Variables.Add(local);
                displayParam.Body.InitLocals = true;
                var ret = displayParam.Body.Instructions.Last();
                if (ret.OpCode != OpCodes.Ret) throw new Exception("Unproved display param return");
                ret.OpCode = OpCodes.Stloc;
                ret.Operand = local;
                il = displayParam.Body.GetILProcessor();
                il.Append(Instruction.Create(OpCodes.Ldarg_1));
                il.Append(Instruction.Create(OpCodes.Ldloc, local));
                il.Append(Instruction.Create(OpCodes.Call, module.ImportReference(param)));
                il.Append(Instruction.Create(OpCodes.Ret));
                (module == utage ? changedUtage : changedGame).Add(displayParam.FullName);
            }

            var mainTable = Method(game, 796);
            var last = mainTable.Body.Instructions.Last();
            if (last.OpCode != OpCodes.Ret) throw new Exception("Unproved table return");
            last.OpCode = OpCodes.Ldarg_1;
            il = mainTable.Body.GetILProcessor();
            il.Append(Instruction.Create(OpCodes.Ldarg_3));
            il.Append(Instruction.Create(OpCodes.Ldarg_S,mainTable.Parameters[4]));
            il.Append(Instruction.Create(OpCodes.Call,game.ImportReference(tableValue)));
            il.Append(Instruction.Create(OpCodes.Ret));
            changedGame.Add(mainTable.FullName);
            var inputName = Method(game, 157);
            int checks = 0;
            foreach (var instruction in inputName.Body.Instructions) {
                var method = instruction.Operand as MethodReference;
                if (method != null && method.DeclaringType.FullName == "System.String" && method.Name == "op_Equality") {
                    instruction.Operand = game.ImportReference(matches);
                    instruction.OpCode = OpCodes.Call;
                    checks++;
                }
            }
            if (checks != 4) throw new Exception("Unexpected name-equality checks: " + checks);
            changedGame.Add(inputName.FullName);
            foreach (var edit in config.literals) {
                var module = edit.assembly == "Utage.dll" ? utage : game;
                var method = Method(module, edit.rid);
                var instructions = method.Body.Instructions.Where(i => i.OpCode == OpCodes.Ldstr && (string)i.Operand == edit.source).ToArray();
                if (instructions.Length == 0) throw new Exception("Missing expected literal: " + edit.source);
                foreach (var instruction in instructions) instruction.Operand = edit.target;
                (edit.assembly == "Utage.dll" ? changedUtage : changedGame).Add(method.FullName);
            }
            Save(utage, Path.Combine(config.output, "Utage.dll"), originalUtage, changedUtage);
            Save(game, Path.Combine(config.output, "Assembly-CSharp.dll"), originalGame, changedGame);
            Console.WriteLine("Static managed transforms saved and independently reopened.");
        }
    }
}
