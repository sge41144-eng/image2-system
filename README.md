# AI 生图网页系统

一个公司局域网内部使用的最小可用 AI 生图系统：

- 前端：React + Vite
- 后端：Python FastAPI
- 图片模型：OpenAI `gpt-image-2`
- API Key 只保存在 `backend/.env`

## 目录结构

```text
.
├── backend/
│   ├── generated/
│   ├── uploads/
│   ├── .env.example
│   ├── main.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── .gitignore
└── README.md
```

## 后端安装与启动

进入后端目录：

```bash
cd backend
```

创建虚拟环境：

```bash
python -m venv .venv
```

如果 Windows 上没有 `python` 命令，可以使用：

```bash
py -m venv .venv
```

Windows PowerShell 激活：

```bash
.\.venv\Scripts\Activate.ps1
```

安装依赖：

```bash
pip install -r requirements.txt
```

如果使用的是 `py` 创建的虚拟环境，激活后同样执行上面的 `pip install` 即可。

复制环境变量文件：

```bash
copy .env.example .env
```

编辑 `backend/.env`，填入你的 OpenAI API Key：

```env
OPENAI_API_KEY=your_api_key_here
```

可选：如果你需要调整模型名或图片质量，也可以在 `backend/.env` 中加入：

```env
OPENAI_TEXT_MODEL=gpt-5.5
OPENAI_IMAGE_MODEL=gpt-image-2
OPENAI_IMAGE_QUALITY=medium
```

启动后端，监听局域网地址：

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

后端接口地址：

```text
http://你的电脑局域网IP:8000
```

健康检查：

```text
http://你的电脑局域网IP:8000/api/health
```

## 前端安装与启动

打开新的终端，进入前端目录：

```bash
cd frontend
```

安装依赖：

```bash
npm install
```

启动前端，监听局域网地址：

```bash
npm run dev
```

浏览器访问：

```text
http://你的电脑局域网IP:3000
```

## 可选前端配置

默认情况下，前端会请求当前访问主机的 `8000` 端口，例如：

```text
http://192.168.1.10:8000
```

如果需要手动指定后端地址，可以在 `frontend/.env` 中配置：

```env
VITE_API_BASE_URL=http://192.168.1.10:8000
```

## 使用流程

1. 输入生图需求。
2. 可选上传产品参考图。
3. 选择比例：`1:1`、`3:4`、`9:16`。
4. 点击生成。
5. 页面会展示生成结果图片和最终发送给图片模型的 prompt。

生成图片会保存到：

```text
backend/generated
```

上传的临时参考图会保存到：

```text
backend/uploads
```

## Railway 部署提示

如果把后端部署到 Railway，建议创建一个后端服务，Root Directory 选择：

```text
backend
```

后端环境变量需要配置：

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_TEXT_BASE_URL=https://fushengyunsuan.cn/v1
OPENAI_IMAGE_BASE_URL=https://image.fushengyunsuan.cn/v1
OPENAI_TEXT_MODEL=gpt-5.5
OPENAI_IMAGE_MODEL=gpt-image-2
OPENAI_IMAGE_QUALITY=medium
```

Railway 会读取 `backend/Procfile` 启动服务：

```text
uvicorn main:app --host 0.0.0.0 --port $PORT
```

如果前端单独部署，需要把前端环境变量设置为你的后端公网地址：

```env
VITE_API_BASE_URL=https://你的后端域名
```

注意：Railway 免费/临时文件系统不适合长期保存生成图片。现在图片保存到 `backend/generated`，服务重启或重新部署后可能丢失；正式使用建议接对象存储。
