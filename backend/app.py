import json
import os
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROMPTS = {
    "xhs": "你是小红书爆款文案编辑。把用户给的素材改写成自然、像真人口吻的小红书种草文案，短句为主，带一点真实使用感，严禁出现“总之”“值得注意的是”“让我们一起”等 AI 腔。",
    "aftersale": "你是高情商电商售后专家。针对用户的售后场景，写一段先安抚情绪、再给明确解决方案的回复，语气真诚自然，不卑不亢，直接能复制发给客户。",
    "review": "你是电商运营分析师。从用户贴的差评里，按「核心痛点」「具体表现」「改进建议」三块提炼，简短直接，方便马上整改。",
}

RATE_LOG = {}
MAX_PER_MIN = 5

def load_key():
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if key:
        return key
    path = os.path.join(os.path.dirname(__file__), "..", ".env")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("DEEPSEEK_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""

def allow_request(ip):
    now = time.time()
    recent = [t for t in RATE_LOG.get(ip, []) if now - t < 60]
    if len(recent) >= MAX_PER_MIN:
        RATE_LOG[ip] = recent
        return False
    recent.append(now)
    RATE_LOG[ip] = recent
    return True

class Handler(BaseHTTPRequestHandler):
    def _send(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(200, {"ok": True})

    def do_GET(self):
        self._send(200, {"status": "ok", "msg": "后端运行中"})

    def do_POST(self):
        if self.path != "/api/generate":
            self._send(404, {"error": "接口不存在"})
            return
        ip = self.headers.get("X-Real-IP") or self.client_address[0]
        if not allow_request(ip):
            print(f"[触发限流] IP={ip} 1分钟内超过{MAX_PER_MIN}次", flush=True)
            self._send(429, {"error": "点太快啦，每分钟最多生成 5 次，休息一分钟再试"})
            return
        length = int(self.headers.get("Content-Length", 0))
        req_data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        mode = req_data.get("mode", "xhs")
        text = (req_data.get("text") or "").strip()
        if not text:
            self._send(400, {"error": "请先输入内容"})
            return
        key = load_key()
        if not key:
            self._send(500, {"error": "没有找到 DEEPSEEK_API_KEY"})
            return
        t0 = time.time()
        payload = json.dumps({
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": PROMPTS.get(mode, PROMPTS["xhs"])},
                {"role": "user", "content": text},
            ],
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.deepseek.com/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            cost = round(time.time() - t0, 2)
            tokens = res.get("usage", {}).get("total_tokens", 0)
            print(f"[调用成功] 功能={mode} 耗时={cost}秒 消耗Token={tokens}", flush=True)
            self._send(200, {"result": res["choices"][0]["message"]["content"]})
        except Exception as e:
            print(f"[调用失败] 功能={mode} 原因={e}", flush=True)
            self._send(502, {"error": "调用失败：" + str(e)})

ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
