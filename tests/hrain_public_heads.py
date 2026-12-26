"""Reuse same-job GitHub responses on rate-limited public runners. No browser token."""
import json
import os
import re
from pathlib import Path


def public_heads(page):
    if os.getenv("GITHUB_ACTIONS")!="true":
        return
    for name in ("atlas","relations"):
        path=Path(os.environ["RUNNER_TEMP"])/("hrain-"+name+".json")
        if not path.exists():
            continue
        body=path.read_bytes()
        result=json.loads(body)
        assert len(result)==1 and re.fullmatch("[a-f0-9]{40}",result[0]["sha"])
        url="https://api.github.com/repos/Hawkar-usls/Hrain/commits?path=assets/janus-json-"+name+"/manifest.json&per_page=1"
        def read(route,body=body):
            response=route.fetch(timeout=15000)
            if response.status in (403,429,502,503,504):
                print("PUBLIC_API_SAME_JOB_READ",response.status,route.request.url,flush=True)
                route.fulfill(body=body,status=200,headers={"Access-Control-Allow-Origin":"*","Content-Type":"application/json"})
            else:
                route.fulfill(response=response)
        page.route(re.compile("^"+re.escape(url)+"$"),read)
