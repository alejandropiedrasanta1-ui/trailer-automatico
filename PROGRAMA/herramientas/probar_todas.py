# -*- coding: utf-8 -*-
"""probar_todas.py - (28-dic, mejora 3200) ¿Cuántos cuadros nuevos pide cada plantilla de un evento ya analizado, antes y después de dejarlas todas
miradas (motor._juez_de_todas)? Con una COPIA de los datos (zona: una carpeta que no exista). «fingido»: un juez de mentira, sin tarjeta, ~8 min;
«real»: la IA de verdad (la zona necesita un enlace «ia» a DATOS/ia), ~20 min y con la PC libre. Bien = al final, 0 o casi 0 en todas.

    python PROGRAMA/herramientas/probar_todas.py PROGRAMA <zona> fingido|real
"""
import os,sys,shutil,time,json,random,hashlib
W,Z,modo=sys.argv[1:4]; B=r"C:\TrailerAutomatico\Datos"
if not os.path.isdir(os.path.join(Z,"analisis")):
    shutil.copytree(os.path.join(B,"analisis"),os.path.join(Z,"analisis"),ignore=shutil.ignore_patterns("cuadros","planes_anteriores","*.tmp"))
    for s in ("plantillas_ref","plantillas_ref_huellas","musica","musica_automaticas","video_dron","fotos_derechas",os.path.join("trabajo","CAPTURAS")):
        if os.path.isdir(os.path.join(B,s)): shutil.copytree(os.path.join(B,s),os.path.join(Z,s))
os.environ.update(TRAILER_DATOS=Z,TRAILER_NO_ESCRIBIR_MATERIAL="1",TRAILER_LIBERAR="0",TRAILER_AVISOS="0",TRAILER_PLAN_VISTA="1")
if modo=="fingido": os.environ.update(CUDA_VISIBLE_DEVICES="-1",TRAILER_DML="0")
sys.path[:0]=[os.path.join(W,d) for d in ("nucleo","armado","analisis","interfaz","entrega")]
import rutas,rendimiento; rendimiento.tope_cpu()
import motor,juez_plan,vision_ia
if modo=="fingido":
    reales=[v for k,v in juez_plan._memoria().items() if not str(k).startswith(("mov|","vl")) and isinstance(v[0],(int,float))]
    malos=sum(1 for v in reales if v[0]<=vision_ia.JUEZ_NOTA_MALA)
    print("ya mirados: %d (malos %.0f %%)"%(len(reales),100*malos/max(1,len(reales))),flush=True)
    C=next(c for c in vars(juez_plan).values() if isinstance(c,type) and hasattr(c,"mirar_juntos"))
    def abrir(self):
        self.listo=True; self.grande="fingida"; self.tuvo_grande=True; return True
    def mirar(self,ruta,t,rec=None):
        r=random.Random(hashlib.md5(("%s|%s|%s"%(os.path.basename(ruta),t,rec)).encode()).hexdigest()); v=r.choice(reales)
        return {"nota":v[0],"motivo":v[1],"ve":v[2] if len(v)>2 else ""}
    C._abrir=abrir; C._mirar=mirar; C._medir_gente=lambda self,*a,**k:None
    nada=lambda:None; C._dudas_de_fondo=lambda self,d:(nada,nada)
    vision_ia.leer_juez=lambda d:(d.get("nota"),d.get("motivo") or ""); motor._aviva_la_grande=lambda *_a:None
    import video_dron; video_dron.mirar_antes=lambda *_a:0
j=json.load(open(motor.am._cache_ruta(),encoding="utf-8")); an={"items":j["items"],"fecha":j.get("fecha")}
L=motor._lo_que_se_puede_armar(an,motor.leer_estado()); print(len(L),"cosas:",[x[0] for x in L],flush=True)
t0=time.time(); viejo=motor._juez_adelantado
def uno(an_,e,t,pl,planear,log=print,avance=None,a_la_vista=False,videos=None):
    a,t1=juez_plan.mirados(),time.time(); r=viejo(an_,e,t,pl,planear,log,avance,a_la_vista,videos)
    if videos is not None: print("  %-26s %4d cuadros nuevos  %5.0f s"%((videos[0]+["VERTICAL "+v for v in videos[1]]+[n for n,_ in pl])[0],juez_plan.mirados()-a,time.time()-t1),flush=True)
    return r
motor._juez_adelantado=uno
r=motor.plan_adelantado(lambda m:None,None,True,False,True)
print("TOTAL",sum((r or {}).get("todas",{}).values()),"cuadros en %.0f s; memoria %d"%(time.time()-t0,juez_plan.mirados()),flush=True)
t1=time.time(); r=motor.plan_adelantado(lambda m:None,None,True,False,True); print("SEGUNDA VEZ:",(r or {}).get("todas"),"%.0f s"%(time.time()-t1))

os.remove(os.path.join(rutas.ANALISIS,motor.JUEZ_TODAS)); print("OTRA VEZ, cada una sola y sin su firma (lo que esperaria la persona):",flush=True); motor.JUEZ_TODAS_VUELTAS=1; motor.JUEZ_TODAS_POCO=10**9
t1=time.time(); r=motor.plan_adelantado(lambda m:None,None,True,False,True); print("NUEVOS AL ARMAR:",(r or {}).get("todas"),"%.0f s"%(time.time()-t1),flush=True)
