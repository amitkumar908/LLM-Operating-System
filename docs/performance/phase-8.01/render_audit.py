"""Observe named committed function components in the development React renderer."""

from collections import defaultdict

from bench import stats
from journeys import Host, frontend
from phase2 import local_browser
from phase705 import button, fixture
from phase712 import repair
from playwright.sync_api import sync_playwright

HOOK = """(() => {
 const samples=[];
 window.renderSamples=samples;
 window.__REACT_DEVTOOLS_GLOBAL_HOOK__={supportsFiber:true,renderers:new Map(),
 inject(r){this.renderers.set(1,r);return 1},onCommitFiberUnmount(){},checkDCE(){},
 onCommitFiberRoot(id,root){
    const visit=f=>{
      const name=f.type?.displayName || f.type?.name;
      if ((f.flags & 1) && name && typeof f.type==='function') samples.push([name,f.actualDuration??null]);
      if(f.subtreeFlags & 1) for(let c=f.child;c;c=c.sibling) visit(c);
    };
    visit(root.current);
 }};
})()"""


def run(root):
    _, app, _ = fixture(root)
    with frontend("development") as dev:
        host = Host(dev)
        origin = host.start(app)
        try:
            with sync_playwright() as pw, local_browser(pw) as browser:
                p = browser.new_page()
                p.add_init_script(HOOK)
                p.goto(origin)
                repair(p, app)
                p.evaluate("renderSamples.length=0")
                for _ in range(4):
                    for name in ("Files", "Memory", "Tasks", "Settings", "Assistant"):
                        button(p, name).click()
                        p.get_by_role("main", name=name, exact=True).wait_for()
                        p.evaluate(
                            "() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
                        )
                rows = p.evaluate("renderSamples")
                assert rows
                groups = defaultdict(list)
                for name, duration in rows:
                    groups[name].append(duration)
                return {
                    name: {
                        "observed_renders": len(v),
                        "inclusive_ms": stats(v)
                        if all(t is not None for t in v)
                        else None,
                    }
                    for name, v in sorted(
                        groups.items(), key=lambda item: -len(item[1])
                    )
                }
        finally:
            host.stop()
