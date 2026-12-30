# -*- coding: utf-8 -*-
"""auditar_llamadas.py - (30-dic) Lo que un «except Exception» esconde, sin correr nada: módulo.nombre que no existe, llamadas con argumentos que no
caben, métodos que faltan y mejoras usadas sin registrar, en todos los .py del programa. 20 s. Lo que sale es para mirar: un nombre puesto al vuelo
(rutas._armado_id) también sale.

    python PROGRAMA/herramientas/auditar_llamadas.py
"""
import ast,os,sys,builtins,collections,re,inspect
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); C=("interfaz","nucleo","analisis","armado","entrega","herramientas","compilar"); M={}
for c in C:
    for d,ds,fs in os.walk(os.path.join(P,c)):
        ds[:]=[x for x in ds if x not in("__pycache__","terceros","plugins")]
        for f in fs:
            if f.endswith(".py"):
                r=os.path.join(d,f)
                try: M.setdefault(f[:-3],(r,ast.parse(open(r,encoding="utf-8-sig").read())))
                except SyntaxError as e: print("SINTAXIS",r,e)
def nombres(t):
    n=set(); est=False
    for x in ast.walk(t):
        if isinstance(x,ast.ImportFrom) and any(a.name=="*" for a in x.names): est=True
    def baja(cu):
        for s in cu:
            if isinstance(s,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef)): n.add(s.name)
            elif isinstance(s,(ast.Import,ast.ImportFrom)): n.update((a.asname or a.name).split(".")[0] for a in s.names)
            else:
                for y in ast.walk(s):
                    if isinstance(y,ast.Name) and isinstance(y.ctx,ast.Store): n.add(y.id)
                    elif isinstance(y,(ast.Import,ast.ImportFrom)): n.update((a.asname or a.name).split(".")[0] for a in y.names)
                    elif isinstance(y,(ast.FunctionDef,ast.ClassDef)): n.add(y.name)
    baja(t.body)
    for x in ast.walk(t):
        if isinstance(x,ast.Global): n.update(x.names)
    return n,est
N={m:nombres(t) for m,(r,t) in M.items()}; F={}
for m,(r,t) in M.items():
    F[m]={s.name:s for s in t.body if isinstance(s,ast.FunctionDef)}
def cabe(fn,call,met=False):
    a=fn.args
    if any(isinstance(x,ast.Starred) for x in call.args) or any(k.arg is None for k in call.keywords): return True
    pos=len(a.posonlyargs)+len(a.args)-(1 if met else 0); np_=len(call.args)
    if np_>pos and not a.vararg: return False
    noms={x.arg for x in a.posonlyargs+a.args+a.kwonlyargs}
    if not a.kwarg and any(k.arg not in noms for k in call.keywords): return False
    todos=[x.arg for x in a.posonlyargs+a.args][1 if met else 0:]; oblig=todos[:len(todos)-len(a.defaults)] if a.defaults else todos
    dados=set(todos[:np_])|{k.arg for k in call.keywords}; return all(o in dados for o in oblig) and all(k.arg in {q.arg for q in call.keywords} for k,d in zip(a.kwonlyargs,a.kw_defaults) if d is None)
malos=collections.Counter()
for m,(r,t) in sorted(M.items()):
    alias={}; loc=collections.Counter(); cuantas=collections.Counter(y.name for y in ast.walk(t) if isinstance(y,ast.FunctionDef))
    for x in ast.walk(t):
        if isinstance(x,ast.Import):
            for a in x.names:
                if a.name in M: alias[a.asname or a.name]=a.name
        elif isinstance(x,ast.ImportFrom) and x.module in M:
            for a in x.names:
                if a.name!="*" and a.name not in N[x.module][0] and not N[x.module][1]: print("IMPORTA %s:%d  %s.%s no existe"%(os.path.relpath(r,P),x.lineno,x.module,a.name)); malos["import"]+=1
        if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Store): loc[x.id]+=1
        if isinstance(x,ast.arg): loc[x.arg]+=1
    for x in ast.walk(t):
        if isinstance(x,ast.Attribute) and isinstance(x.value,ast.Name) and x.value.id in alias and not loc[x.value.id] and isinstance(x.ctx,ast.Load):
            q=alias[x.value.id]
            if x.attr not in N[q][0] and not N[q][1] and not x.attr.startswith("__"): print("FALTA   %s:%d  %s.%s"%(os.path.relpath(r,P),x.lineno,q,x.attr)); malos["falta"]+=1
        if isinstance(x,ast.Call):
            f=None
            if isinstance(x.func,ast.Attribute) and isinstance(x.func.value,ast.Name) and x.func.value.id in alias and not loc[x.func.value.id]: f=F[alias[x.func.value.id]].get(x.func.attr); q=x.func.attr
            elif isinstance(x.func,ast.Name) and not loc[x.func.id]:
                f=F[m].get(x.func.id) if cuantas[x.func.id]==1 else None; q=x.func.id
            if f is not None and not f.decorator_list and not cabe(f,x): print("NO CABE %s:%d  %s(…)"%(os.path.relpath(r,P),x.lineno,q)); malos["args"]+=1
    for cl in [x for x in ast.walk(t) if isinstance(x,ast.ClassDef)]:
        met={s.name:s for s in cl.body if isinstance(s,ast.FunctionDef)}; bases=[ast.unparse(b) for b in cl.bases]
        propio=all(b in("object","Exception","dict","list","threading.Thread") for b in bases); asig={y.attr for y in ast.walk(cl) if isinstance(y,ast.Attribute) and isinstance(y.ctx,ast.Store) and isinstance(y.value,ast.Name) and y.value.id=="self"}|{y.id for s in cl.body for y in ast.walk(s) if isinstance(y,ast.Name) and isinstance(y.ctx,ast.Store)}
        for x in ast.walk(cl):
            if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and isinstance(x.func.value,ast.Name) and x.func.value.id=="self":
                k=x.func.attr
                if k in met and not met[k].decorator_list and not cabe(met[k],x,True): print("NO CABE %s:%d  %s.%s(…)"%(os.path.relpath(r,P),x.lineno,cl.name,k)); malos["args"]+=1
                elif not bases and propio and k not in met and k not in asig and not any(s.name=="__getattr__" for s in cl.body if isinstance(s,ast.FunctionDef)): print("METODO  %s:%d  %s.%s"%(os.path.relpath(r,P),x.lineno,cl.name,k)); malos["metodo"]+=1
reg=set(); usa=collections.defaultdict(set)
for m,(r,t) in M.items():
    for x in ast.walk(t):
        if isinstance(x,ast.Call) and x.args and isinstance(x.args[0],ast.Constant) and isinstance(x.args[0].value,int):
            n=ast.unparse(x.func)
            if m=="mejoras" and n=="registrar": reg.add(x.args[0].value)
            elif re.search(r"(^|\.)_?(mejora|activa|activo|con)$",n) and x.args[0].value>1: usa[x.args[0].value].add(m)
print("mejoras usadas sin registrar:",sorted((k,sorted(v)[:2]) for k,v in usa.items() if k not in reg)[:30]); print(dict(malos),"archivos",len(M))
