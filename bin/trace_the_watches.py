import os,re
src=open("/opt/cram/bin/measure.py").read()
src=src.replace('''        for entry in list(running):
            node, way''','''        for entry in list(running):
            trace(entry[0])
            node, way''',1)
src=src.replace("class Watch(",'''count=[0]
def trace(node):
    count[0]+=1
    sc=node.statechart
    if sc is None: return
    from giskardpy.motion_statechart.monitors.progress_monitors import StillProgressing
    t=node.context.tick_count
    if t==trace.last: return
    trace.last=t
    if t<1500 or not any(type(k).__name__=='LeaveTheSinkAction' for k in sc.nodes): return
    print('STATES',t,node.life_cycle_state.name,[(type(k).__name__,k.index,k.life_cycle_state.name,str(k.observation_state)) for k in sc.nodes if k.index>=53],flush=True)
    out=[]
    for n in sc.nodes:
        if isinstance(n,StillProgressing) and n.life_cycle_state.name=="RUNNING":
            m=n._not_approaching if hasattr(n,"_not_approaching") else None
            mon=[k for k in sc.nodes if type(k).__name__=="NoMonitoredTaskApproachingItsGoal" and k.name.startswith(n.name+"/")]
            timers=[k for k in sc.nodes if k.name==n.name+"/timer"]
            out.append((n.name, n.index if hasattr(n,"index") else "", str(n.monitored_node)[:30], n.timeout.total_seconds(), [ (x.name, round(float(getattr(x,"_elapsed",getattr(x,"elapsed",-1)) or 0),2)) for x in timers][:1], [(k.name.split("/")[0], round(float(e),5), round(float(b),5), round(float(s),2)) for x in mon for k,e,b,s in zip(x.monitored_tasks,x._previous_errors,x._errors_at_last_progress,x._seconds_since_last_progress) if e==e][:5]))
    p=node.robot.root.global_pose.to_np()[:3,3].round(4)
    print("TRACE",t,p,out,flush=True)
trace.last=None


class Watch(''',1)
exec(compile(src,"measure","exec"))
