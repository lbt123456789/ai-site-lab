# 合规国模实用工具站（Docker + Nginx + Python）

使用 Docker Compose 编排的轻量级 AI 工具站，内置 Nginx 反向代理、接口限流与 Token 消耗日志，接入 DeepSeek 官方 API。

## 快速启动

1. 复制 `.env.example` 为 `.env`，填入自己的 `DEEPSEEK_API_KEY`
2. 运行 `docker-compose up -d --build`
3. 浏览器访问 `http://localhost:8088`
