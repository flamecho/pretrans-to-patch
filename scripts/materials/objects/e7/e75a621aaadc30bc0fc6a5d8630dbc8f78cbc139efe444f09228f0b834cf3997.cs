// Read-only metadata/IL verification. Never invokes any target method.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class VerifyManaged {
    static JavaScriptSerializer Json=new JavaScriptSerializer { MaxJsonLength=Int32.MaxValue };
    static IEnumerable<TypeDefinition> Types(TypeDefinition t) {
        yield return t;
        foreach(var n in t.NestedTypes) foreach(var v in Types(n)) yield return v;
    }
    static IEnumerable<TypeDefinition> Types(ModuleDefinition m) {
        return m.Types.SelectMany(t=>Types(t));
    }
    static string Attrs(Mono.Cecil.ICustomAttributeProvider p) {
        return String.Join("|",p.CustomAttributes.Select(a=>a.Constructor.FullName+":"+Convert.ToBase64String(a.GetBlob())).ToArray());
    }
    static string Field(FieldDefinition f) {
        return f.FullName+"|"+f.Attributes+"|"+f.Constant+"|"+Attrs(f);
    }
    static string Method(MethodDefinition m) {
        return m.FullName+"|"+m.Attributes+"|"+m.ImplAttributes+"|"+m.CallingConvention+"|"+Attrs(m)+"|"+
            String.Join("|",m.Parameters.Select(p=>p.Name+":"+p.Attributes+":"+p.Constant+":"+Attrs(p)).ToArray());
    }
    static string Body(MethodDefinition m) {
        if(!m.HasBody)return "none";
        var code=m.Body.Instructions;
        Func<Instruction,int> index=i=>i==null?-1:code.IndexOf(i);
        return String.Join("\n",code.Select(i=>{
            string op=i.Operand==null?"":i.Operand.ToString();
            if(i.Operand is Instruction)op="B"+index((Instruction)i.Operand);
            if(i.Operand is Instruction[])op="S"+String.Join(",",((Instruction[])i.Operand).Select(v=>index(v).ToString()).ToArray());
            return i.OpCode.Name+" "+op;
        }).Concat(m.Body.ExceptionHandlers.Select(e=>"EH"+e.HandlerType+":"+index(e.TryStart)+":"+index(e.TryEnd)+":"+index(e.HandlerStart)+":"+index(e.HandlerEnd)+":"+index(e.FilterStart)+":"+e.CatchType))
        .Concat(m.Body.Variables.Select(v=>"LOCAL "+v.VariableType.FullName))
        .Concat(new[]{"INIT "+m.Body.InitLocals}).ToArray());
    }
    static int StackCheck(MethodDefinition m) {
        var code=m.Body.Instructions;
        var heights=new Dictionary<Instruction,int>();
        var queue=new Queue<KeyValuePair<Instruction,int>>();
        Action<Instruction,int> add=(i,h)=>{if(i!=null)queue.Enqueue(new KeyValuePair<Instruction,int>(i,h));};
        add(code[0],0);
        foreach(var e in m.Body.ExceptionHandlers) {
            add(e.HandlerStart,e.HandlerType==ExceptionHandlerType.Catch?1:0);
            if(e.FilterStart!=null)add(e.FilterStart,1);
        }
        int maximum=0;
        while(queue.Count>0) {
            var next=queue.Dequeue();var ins=next.Key;int h=next.Value;
            if(heights.ContainsKey(ins)) {
                if(heights[ins]!=h)throw new Exception("Stack join mismatch "+m.FullName+" "+ins);
                continue;
            }
            heights[ins]=h;maximum=Math.Max(maximum,h);
            int pop,push;
            var p=ins.OpCode.StackBehaviourPop.ToString();
            var q=ins.OpCode.StackBehaviourPush.ToString();
            var call=ins.Operand as MethodReference;
            if(p=="Varpop") {
                if(ins.OpCode==OpCodes.Ret)pop=m.ReturnType.FullName=="System.Void"?0:1;
                else if(call!=null)pop=call.Parameters.Count+(call.HasThis&&ins.OpCode!=OpCodes.Newobj?1:0);
                else throw new Exception("Unknown stack pop "+ins);
            } else if(p=="PopAll")pop=h;
            else pop=p=="Pop0"?0:p.Split('_').Length;
            if(q=="Varpush") {
                if(ins.OpCode==OpCodes.Newobj)push=1;
                else if(call!=null)push=call.ReturnType.FullName=="System.Void"?0:1;
                else throw new Exception("Unknown stack push "+ins);
            } else push=q=="Push0"?0:q.Split('_').Length;
            if(h<pop)throw new Exception("Stack underflow "+m.FullName+" "+ins);
            h=h-pop+push;maximum=Math.Max(maximum,h);
            if(ins.OpCode==OpCodes.Leave||ins.OpCode==OpCodes.Leave_S)h=0;
            if(ins.OpCode.FlowControl==FlowControl.Return||ins.OpCode.FlowControl==FlowControl.Throw) {
                if(h!=0)throw new Exception("Stack not empty at return "+m.FullName+" "+ins);
                continue;
            }
            if(ins.Operand is Instruction)add((Instruction)ins.Operand,h);
            else if(ins.Operand is Instruction[])foreach(var target in (Instruction[])ins.Operand)add(target,h);
            if(ins.OpCode.FlowControl!=FlowControl.Branch)add(ins.Next,h);
        }
        if(maximum>m.Body.MaxStackSize)throw new Exception("MaxStack too small "+m.FullName);
        return maximum;
    }
    public static void Main(string[] args) {
        string original=args[0],candidate=args[1],output=args[2];
        var config=Json.Deserialize<Config>(File.ReadAllText(args[3]));
        var reports=new List<object>();
        foreach(var name in new[]{"Utage.dll","Assembly-CSharp.dll"}) {
            var resolver=new DefaultAssemblyResolver();resolver.AddSearchDirectory(candidate);resolver.AddSearchDirectory(original);
            var p=new ReaderParameters { AssemblyResolver=resolver,ReadingMode=ReadingMode.Immediate };
            using(var a=ModuleDefinition.ReadModule(Path.Combine(original,name),p))
            using(var b=ModuleDefinition.ReadModule(Path.Combine(candidate,name),p)) {
                if(a.Assembly.Name.FullName!=b.Assembly.Name.FullName)throw new Exception("Assembly identity changed");
                var oldTypes=Types(a).ToDictionary(t=>t.FullName);
                var newTypes=Types(b).ToDictionary(t=>t.FullName);
                if(!oldTypes.Keys.OrderBy(t=>t).SequenceEqual(newTypes.Keys.OrderBy(t=>t)))throw new Exception("Type set changed");
                var modified=new List<string>();var added=new List<string>();var stacks=new Dictionary<string,int>();
                int unchanged=0,fields=0;
                foreach(var pair in oldTypes) {
                    var t=pair.Value;var u=newTypes[pair.Key];
                    if(t.Attributes!=u.Attributes||Convert.ToString(t.BaseType)!=Convert.ToString(u.BaseType)||Attrs(t)!=Attrs(u))throw new Exception("Type metadata changed "+pair.Key);
                    if(!t.Interfaces.Select(i=>i.InterfaceType.FullName).SequenceEqual(u.Interfaces.Select(i=>i.InterfaceType.FullName)))throw new Exception("Interfaces changed");
                    if(!t.Properties.Select(x=>x.FullName+":"+x.Attributes).SequenceEqual(u.Properties.Select(x=>x.FullName+":"+x.Attributes)))throw new Exception("Properties changed");
                    if(!t.Events.Select(x=>x.FullName+":"+x.Attributes).SequenceEqual(u.Events.Select(x=>x.FullName+":"+x.Attributes)))throw new Exception("Events changed");
                    foreach(var f in t.Fields) {
                        if(Field(f)!=Field(u.Fields.Single(v=>v.FullName==f.FullName)))throw new Exception("Field metadata changed "+f);
                        fields++;
                    }
                    foreach(var f in u.Fields.Where(v=>!t.Fields.Any(w=>w.FullName==v.FullName)))
                        if((f.Name!="CrownChineseAliases"&&f.Name!="CrownChineseChoiceSources")||!f.IsStatic||!f.IsPrivate)throw new Exception("Unexpected field "+f);
                    foreach(var m in t.Methods) {
                        var n=u.Methods.Single(v=>v.FullName==m.FullName);
                        if(Method(m)!=Method(n))throw new Exception("Method metadata changed "+m);
                        if(Body(m)==Body(n))unchanged++;
                        else {modified.Add(n.FullName);stacks[n.FullName]=StackCheck(n);}
                    }
                    foreach(var n in u.Methods.Where(v=>!t.Methods.Any(w=>w.FullName==v.FullName))) {
                        if(!n.Name.StartsWith("CrownChinese")||!n.IsPublic||!n.IsStatic)throw new Exception("Unexpected added method");
                        added.Add(n.FullName);stacks[n.FullName]=StackCheck(n);
                    }
                }
                var refs=b.AssemblyReferences.Select(r=>r.FullName).Except(a.AssemblyReferences.Select(r=>r.FullName)).ToArray();
                foreach(var r in b.AssemblyReferences)if(!File.Exists(Path.Combine(original,r.Name+".dll")))throw new Exception("Missing referenced assembly "+r);
                foreach(var r in b.GetMemberReferences().OfType<MethodReference>().Where(r=>r.Name.StartsWith("CrownChinese")))
                    if(r.Resolve()==null)throw new Exception("Unresolved added call "+r);
                if(name=="Utage.dll") {
                    var make=Types(b).SelectMany(t=>t.Methods).Single(m=>m.Name=="CrownChineseBuildAliases");
                    var values=make.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ldstr).Select(i=>(string)i.Operand).ToArray();
                    if(values.Length!=config.aliases.Count*2)throw new Exception("Alias count mismatch");
                    for(int i=0;i<values.Length;i+=2)if(config.aliases[values[i]]!=values[i+1])throw new Exception("Alias value mismatch");
                }
                if(modified.Count!=(name=="Utage.dll"?4:10)||added.Count!=(name=="Utage.dll"?6:4))throw new Exception("Unexpected method counts");
                reports.Add(new{name,unchanged_methods=unchanged,modified_methods=modified,added_methods=added,
                    existing_fields_verified=fields,added_assembly_references=refs,stack_checks=stacks,
                    runtime_tested=false,target_code_executed=false});
                Console.WriteLine(name+": metadata and IL stacks passed; unchanged methods "+unchanged);
            }
        }
        File.WriteAllText(output,Json.Serialize(reports),new System.Text.UTF8Encoding(false));
    }
}
