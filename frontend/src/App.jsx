import {
  Clock3,
  Download,
  ExternalLink,
  ImagePlus,
  Loader2,
  SlidersHorizontal,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

const resolutionPresets = [
  { value: "auto", label: "自动", detail: "按提示词" },
  { value: "standard", label: "标准", detail: "1024" },
  { value: "high", label: "高清", detail: "1536" },
  { value: "ultra", label: "超清", detail: "2048" },
];

function getApiBaseUrl() {
  if (import.meta.env.VITE_API_BASE_URL) {
    return import.meta.env.VITE_API_BASE_URL.replace(/\/$/, "");
  }

  return `${window.location.protocol}//${window.location.hostname}:8000`;
}

function createFileId(file, index) {
  return [
    file.name,
    file.size,
    file.lastModified,
    Date.now(),
    index,
    Math.random().toString(36).slice(2),
  ].join("-");
}

function formatDuration(ms) {
  const totalSeconds = Math.max(0, Math.floor(ms / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  const centiseconds = Math.floor((ms % 1000) / 10);

  if (minutes > 0) {
    return `${minutes}:${String(seconds).padStart(2, "0")}.${String(centiseconds).padStart(2, "0")}`;
  }

  return `${seconds}.${String(centiseconds).padStart(2, "0")} 秒`;
}

export default function App() {
  const apiBaseUrl = useMemo(() => getApiBaseUrl(), []);
  const [requirement, setRequirement] = useState("");
  const [resolutionPreset, setResolutionPreset] = useState("auto");
  const [files, setFiles] = useState([]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [startedAt, setStartedAt] = useState(null);
  const [elapsedMs, setElapsedMs] = useState(0);
  const [lastElapsedMs, setLastElapsedMs] = useState(null);

  useEffect(() => {
    if (!isLoading || !startedAt) {
      return undefined;
    }

    const timer = window.setInterval(() => {
      setElapsedMs(Date.now() - startedAt);
    }, 100);

    return () => window.clearInterval(timer);
  }, [isLoading, startedAt]);

  function handleFileChange(event) {
    try {
      const selectedFiles = Array.from(event.target.files ?? []);
      if (selectedFiles.length === 0) {
        return;
      }

      const nextFiles = selectedFiles.map((file, index) => ({
        id: createFileId(file, index),
        file,
        previewUrl: URL.createObjectURL(file),
      }));

      setFiles((currentFiles) => [...currentFiles, ...nextFiles]);
      setError("");
    } catch (err) {
      setError("图片读取失败，请换 Safari、Chrome 或系统浏览器，并确认浏览器有相册权限。");
    } finally {
      event.target.value = "";
    }
  }

  function removeFile(fileId) {
    setFiles((currentFiles) => {
      const fileToRemove = currentFiles.find((item) => item.id === fileId);
      if (fileToRemove) {
        URL.revokeObjectURL(fileToRemove.previewUrl);
      }

      return currentFiles.filter((item) => item.id !== fileId);
    });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setResult(null);

    if (!requirement.trim()) {
      setError("请输入生图需求。");
      return;
    }

    const formData = new FormData();
    formData.append("requirement", requirement.trim());
    formData.append("resolution_preset", resolutionPreset);
    files.forEach(({ file }) => {
      formData.append("product_images", file);
    });

    const requestStartedAt = Date.now();
    setStartedAt(requestStartedAt);
    setElapsedMs(0);
    setLastElapsedMs(null);
    setIsLoading(true);

    try {
      const response = await fetch(`${apiBaseUrl}/api/generate`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "生成失败，请稍后重试。");
      }

      setResult(data);
    } catch (err) {
      setError(err.message || "生成失败，请稍后重试。");
    } finally {
      const totalElapsedMs = Date.now() - requestStartedAt;
      setElapsedMs(totalElapsedMs);
      setLastElapsedMs(totalElapsedMs);
      setIsLoading(false);
    }
  }

  return (
    <main className="app-shell">
      <section className="workspace">
        <div className="control-panel">
          <div className="brand-row">
            <div className="brand-mark">
              <Sparkles size={22} />
            </div>
            <div>
              <h1>AI 生图系统</h1>
              <p>局域网内部最小可用版</p>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="form-stack">
            <label className="field">
              <span>生图需求</span>
              <textarea
                value={requirement}
                onChange={(event) => setRequirement(event.target.value)}
                placeholder=""
                rows={7}
              />
            </label>

            <div className="field">
              <span>参考图 / 产品图</span>
              <label className="upload-box">
                <input type="file" accept="image/*" multiple onChange={handleFileChange} />
                <div className="upload-empty">
                  <Upload size={24} />
                  <strong>点击上传多张图片</strong>
                  <small>如果手机不支持多选，可以一次选一张，重复添加</small>
                </div>
              </label>

              {files.length > 0 && (
                <div className="preview-grid">
                  {files.map((item, index) => (
                    <div className="preview-item" key={item.id}>
                      <img src={item.previewUrl} alt={`参考图 ${index + 1}`} />
                      <span>{index + 1}</span>
                      <button
                        type="button"
                        aria-label={`删除第 ${index + 1} 张图片`}
                        onClick={() => removeFile(item.id)}
                      >
                        <X size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="field">
              <span>画质分辨率</span>
              <div className="resolution-group">
                {resolutionPresets.map((item) => (
                  <button
                    key={item.value}
                    type="button"
                    className={
                      resolutionPreset === item.value
                        ? "resolution active"
                        : "resolution"
                    }
                    onClick={() => setResolutionPreset(item.value)}
                  >
                    <SlidersHorizontal size={16} />
                    <strong>{item.label}</strong>
                    <small>{item.detail}</small>
                  </button>
                ))}
              </div>
            </div>

            {(isLoading || lastElapsedMs !== null || result?.elapsed_seconds) && (
              <div className="timer-panel">
                <Clock3 size={18} />
                <div>
                  <strong>{isLoading ? "正在生成" : "本次用时"}</strong>
                  <span>
                    {isLoading
                      ? formatDuration(elapsedMs)
                      : formatDuration(lastElapsedMs ?? result.elapsed_seconds * 1000)}
                    {result?.elapsed_seconds &&
                      ` · 后端 ${result.elapsed_seconds.toFixed(2)} 秒`}
                  </span>
                </div>
              </div>
            )}

            {error && <div className="error-message">{error}</div>}

            <button className="generate-button" type="submit" disabled={isLoading}>
              {isLoading ? <Loader2 className="spin" size={20} /> : <ImagePlus size={20} />}
              {isLoading ? `生成中 ${formatDuration(elapsedMs)}` : "生成图片"}
            </button>
          </form>
        </div>

        <div className="result-panel">
          <div className="result-image-frame">
            {isLoading ? (
              <div className="placeholder">
                <Loader2 className="spin" size={36} />
                <span>正在生成图片 · {formatDuration(elapsedMs)}</span>
              </div>
            ) : result?.image_url ? (
              <img src={result.image_url} alt="生成结果" />
            ) : (
              <div className="placeholder">
                <ImagePlus size={42} />
                <span>生成结果会显示在这里</span>
              </div>
            )}
          </div>

          {result?.image_url && (
            <div className="result-actions">
              <a className="result-action primary" href={result.image_url} download={result.filename || "generated.png"}>
                <Download size={18} />
                下载图片
              </a>
              <a className="result-action" href={result.image_url} target="_blank" rel="noreferrer">
                <ExternalLink size={18} />
                打开原图
              </a>
              <p>
                服务器保存位置：backend/generated/{result.filename || "生成图片文件"}
                <br />
                手机保存到相册：点“打开原图”后长按图片，选择保存图片。
              </p>
            </div>
          )}

          <div className="prompt-panel">
            <div className="prompt-header">
              <h2>最终 Prompt</h2>
              {result?.size && (
                <span>
                  {result.resolution_label || "自动"} · {result.size}
                  {typeof result.reference_count === "number" &&
                    ` · ${result.reference_count} 张参考图`}
                </span>
              )}
            </div>
            <pre>{result?.final_prompt || "等待生成后显示最终发送给图片模型的 prompt。"}</pre>
          </div>
        </div>
      </section>
    </main>
  );
}
