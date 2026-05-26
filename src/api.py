"""CDP Service —— 纯数据 REST API"""
import json
import uuid
import os as _os
import logging
from datetime import datetime, timedelta

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import tempfile

from src.config import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("cdp-service")

app = FastAPI(
    title="CDP Service",
    description="CDP 数据服务 —— 人群管理、营销活动、数据看板、知识库",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ========== Mock Data（后续可替换为数据库） ==========

_mock_segments = [
    {"id": "seg_001", "name": "高价值会员", "rules": "等级>=VIP3 AND 月消费>300",
     "size": 125000, "created_at": "2025-05-01", "status": "ready"},
    {"id": "seg_002", "name": "沉睡用户(30天)", "rules": "last_active_days>=30",
     "size": 89000, "created_at": "2025-05-10", "status": "ready"},
    {"id": "seg_003", "name": "母婴用户", "rules": "category_preference=母婴用品",
     "size": 56000, "created_at": "2025-05-15", "status": "ready"},
    {"id": "seg_004", "name": "618大促意向用户", "rules": "promo_click>=5 AND last_7d_browse>=10",
     "size": 34000, "created_at": "2025-05-20", "status": "calculating"},
]

_mock_campaigns = [
    {"id": "camp_001", "name": "美妆会员日专场", "segment_id": "seg_001",
     "segment_name": "高价值会员", "channels": ["短信", "APP推送"], "budget": 50000,
     "start_date": "2025-06-01", "status": "running", "created_at": "2025-05-20",
     "stats": {"reach": 85000, "click": 32000, "convert": 4800, "revenue": 156000}},
    {"id": "camp_002", "name": "沉睡用户唤醒计划", "segment_id": "seg_002",
     "segment_name": "沉睡用户(30天)", "channels": ["APP推送", "微信"],
     "budget": 30000, "start_date": "2025-06-15", "status": "draft",
     "created_at": "2025-05-25",
     "stats": {"reach": 0, "click": 0, "convert": 0, "revenue": 0}},
    {"id": "camp_003", "name": "618母婴大促", "segment_id": "seg_003",
     "segment_name": "母婴用户", "channels": ["短信", "APP推送", "微信"],
     "budget": 80000, "start_date": "2025-06-15", "status": "running",
     "created_at": "2025-05-28",
     "stats": {"reach": 42000, "click": 18000, "convert": 3200, "revenue": 98000}},
]


# ========== 数据模型 ==========

class SegmentCreate(BaseModel):
    name: str = Field(..., description="人群包名称")
    rules: str = Field(..., description="圈选规则")
    estimated_size: int = Field(default=0)


class CampaignCreate(BaseModel):
    name: str = Field(..., description="活动名称")
    segment_id: str = Field(..., description="目标人群ID")
    channels: str = Field(..., description="投放渠道，逗号分隔")
    budget: int = Field(default=0)
    start_date: str = Field(default="")


class KBDocCreate(BaseModel):
    title: str = Field(..., description="文档标题")
    content: str = Field(..., description="文档内容")


# ========== 基础路由 ==========

@app.get("/")
async def root():
    return {
        "name": "CDP Service",
        "version": "1.0.0",
        "endpoints": {
            "health": "GET /api/health",
            "dashboard": "GET /api/cdp/dashboard",
            "segments": "GET/POST /api/cdp/segments",
            "campaigns": "GET/POST /api/cdp/campaigns",
            "kb": "GET/POST /api/kb/docs",
        },
    }


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "CDP Service", "segments": len(_mock_segments), "campaigns": len(_mock_campaigns)}


# ========== CDP 数据看板 ==========

@app.get("/api/cdp/dashboard")
async def cdp_dashboard():
    total_audience = sum(s["size"] for s in _mock_segments if s["status"] == "ready")
    running_camps = [c for c in _mock_campaigns if c["status"] == "running"]
    draft_camps = [c for c in _mock_campaigns if c["status"] == "draft"]
    total_revenue = sum(c["stats"]["revenue"] for c in _mock_campaigns)
    total_reach = sum(c["stats"]["reach"] for c in _mock_campaigns)
    total_convert = sum(c["stats"]["convert"] for c in _mock_campaigns)

    return {
        "overview": {
            "total_segments": len(_mock_segments),
            "total_audience": total_audience,
            "active_campaigns": len(running_camps),
            "draft_campaigns": len(draft_camps),
            "total_revenue": total_revenue,
            "total_reach": total_reach,
            "total_conversions": total_convert,
            "avg_conversion_rate": f"{total_convert / max(total_reach, 1) * 100:.2f}%",
        },
        "recent_segments": _mock_segments[-5:],
        "recent_campaigns": _mock_campaigns[-3:],
    }


# ========== 人群管理 ==========

@app.get("/api/cdp/segments")
async def list_segments(status: str = ""):
    result = _mock_segments
    if status:
        result = [s for s in result if s["status"] == status]
    return {"total": len(result), "segments": result}


@app.post("/api/cdp/segments")
async def create_segment(req: SegmentCreate):
    seg = {
        "id": f"seg_{uuid.uuid4().hex[:6]}",
        "name": req.name,
        "rules": req.rules,
        "size": req.estimated_size,
        "created_at": datetime.now().strftime("%Y-%m-%d"),
        "status": "calculating",
    }
    _mock_segments.append(seg)
    return {"success": True, "segment": seg}


@app.get("/api/cdp/segments/{segment_id}")
async def get_segment(segment_id: str):
    seg = next((s for s in _mock_segments if s["id"] == segment_id), None)
    if not seg:
        raise HTTPException(status_code=404, detail="人群包不存在")
    return seg


@app.get("/api/cdp/segments/{segment_id}/profile")
async def segment_profile(segment_id: str):
    seg = next((s for s in _mock_segments if s["id"] == segment_id), None)
    if not seg:
        raise HTTPException(status_code=404, detail="人群包不存在")
    return {
        "segment": seg,
        "profile": {
            "gender": {"男": "32%", "女": "68%"},
            "age": {"18-25": "15%", "26-35": "42%", "36-45": "28%", "46+": "15%"},
            "city_tier": {"一线": "35%", "新一线": "28%", "二线": "22%", "三线及以下": "15%"},
            "avg_order_value": 358,
            "top_categories": ["美妆个护", "母婴用品", "食品饮料", "家居日用"],
            "active_days_per_month": 12.5,
        },
    }


@app.delete("/api/cdp/segments/{segment_id}")
async def delete_segment(segment_id: str):
    global _mock_segments
    _mock_segments = [s for s in _mock_segments if s["id"] != segment_id]
    return {"success": True}


# ========== 营销活动 ==========

@app.get("/api/cdp/campaigns")
async def list_campaigns(status: str = ""):
    result = _mock_campaigns
    if status:
        result = [c for c in result if c["status"] == status]
    return {"total": len(result), "campaigns": result}


@app.post("/api/cdp/campaigns")
async def create_campaign(req: CampaignCreate):
    seg = next((s for s in _mock_segments if s["id"] == req.segment_id), None)
    camp = {
        "id": f"camp_{uuid.uuid4().hex[:6]}",
        "name": req.name,
        "segment_id": req.segment_id,
        "segment_name": seg["name"] if seg else "未知人群",
        "channels": [c.strip() for c in req.channels.split(",")],
        "budget": req.budget,
        "start_date": req.start_date or (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"),
        "status": "draft",
        "created_at": datetime.now().strftime("%Y-%m-%d"),
        "stats": {"reach": 0, "click": 0, "convert": 0, "revenue": 0},
    }
    _mock_campaigns.append(camp)
    return {"success": True, "campaign": camp}


@app.get("/api/cdp/campaigns/{campaign_id}")
async def get_campaign(campaign_id: str):
    camp = next((c for c in _mock_campaigns if c["id"] == campaign_id), None)
    if not camp:
        raise HTTPException(status_code=404, detail="活动不存在")
    return camp


@app.get("/api/cdp/campaigns/{campaign_id}/report")
async def campaign_report(campaign_id: str):
    camp = next((c for c in _mock_campaigns if c["id"] == campaign_id), None)
    if not camp:
        raise HTTPException(status_code=404, detail="活动不存在")
    s = camp["stats"]
    reach = s["reach"] or 1
    return {
        "campaign": camp,
        "report": {
            "reach": s["reach"], "click": s["click"],
            "click_rate": f"{s['click'] / reach * 100:.1f}%",
            "convert": s["convert"],
            "conversion_rate": f"{s['convert'] / reach * 100:.2f}%",
            "revenue": s["revenue"],
            "roi": f"{s['revenue'] / max(camp.get('budget', 10000), 10000):.1f}",
        },
    }


@app.patch("/api/cdp/campaigns/{campaign_id}/status")
async def update_campaign_status(campaign_id: str, status: str = "running"):
    camp = next((c for c in _mock_campaigns if c["id"] == campaign_id), None)
    if not camp:
        raise HTTPException(status_code=404, detail="活动不存在")
    camp["status"] = status
    return {"success": True, "campaign": camp}


# ========== 知识库 ==========

_kb_docs = {}
_KB_FILE = _os.path.join(_os.path.dirname(_os.path.dirname(__file__)), "data", "kb.json")


def _load_kb():
    global _kb_docs
    try:
        _os.makedirs(_os.path.dirname(_KB_FILE), exist_ok=True)
        if _os.path.exists(_KB_FILE):
            with open(_KB_FILE, "r", encoding="utf-8") as f:
                _kb_docs = json.load(f)
    except Exception:
        _kb_docs = {}


def _save_kb():
    try:
        _os.makedirs(_os.path.dirname(_KB_FILE), exist_ok=True)
        with open(_KB_FILE, "w", encoding="utf-8") as f:
            json.dump(_kb_docs, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


_load_kb()


@app.get("/api/kb/docs")
async def list_kb_docs():
    return {"total": len(_kb_docs), "docs": [{"id": k, **v} for k, v in _kb_docs.items()]}


@app.post("/api/kb/docs")
async def create_kb_doc(req: KBDocCreate):
    doc_id = uuid.uuid4().hex[:8]
    _kb_docs[doc_id] = {
        "title": req.title, "content": req.content[:50000],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "size": len(req.content),
    }
    _save_kb()
    return {"success": True, "doc": {"id": doc_id, **_kb_docs[doc_id]}}


@app.get("/api/kb/search")
async def search_kb(q: str = ""):
    if not q:
        return {"results": []}
    results = []
    for doc_id, doc in _kb_docs.items():
        if q.lower() in doc["title"].lower() or q.lower() in doc["content"].lower():
            idx = doc["content"].lower().find(q.lower())
            start = max(0, idx - 80)
            end = min(len(doc["content"]), idx + len(q) + 80)
            snippet = doc["content"][start:end]
            if start > 0:
                snippet = "..." + snippet
            if end < len(doc["content"]):
                snippet += "..."
            results.append({
                "id": doc_id, "title": doc["title"],
                "snippet": snippet, "created_at": doc["created_at"],
            })
    return {"results": results[:20]}


@app.delete("/api/kb/docs/{doc_id}")
async def delete_kb_doc(doc_id: str):
    if doc_id not in _kb_docs:
        raise HTTPException(status_code=404, detail="文档不存在")
    del _kb_docs[doc_id]
    _save_kb()
    return {"success": True}


@app.get("/api/kb/context")
async def kb_context():
    if not _kb_docs:
        return {"context": ""}
    return {"context": "\n\n".join([f"## {d['title']}\n{d['content'][:2000]}" for d in _kb_docs.values()])}


@app.post("/api/kb/parse")
async def parse_file(file: UploadFile = File(...)):
    content = ""
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    raw = await file.read()

    try:
        if ext in ("txt", "md", "json", "csv", "html"):
            content = raw.decode("utf-8", errors="replace")
        elif ext == "docx":
            with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
                tmp.write(raw); tmp_path = tmp.name
            try:
                from docx import Document
                doc = Document(tmp_path)
                content = "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
            finally:
                _os.unlink(tmp_path)
        elif ext in ("xlsx", "xls"):
            with tempfile.NamedTemporaryFile(suffix="." + ext, delete=False) as tmp:
                tmp.write(raw); tmp_path = tmp.name
            try:
                import openpyxl
                wb = openpyxl.load_workbook(tmp_path, read_only=True, data_only=True)
                parts = []
                for name in wb.sheetnames:
                    ws = wb[name]
                    parts.append(f"=== Sheet: {name} ===")
                    for row in ws.iter_rows(values_only=True):
                        parts.append("\t".join([str(c) if c is not None else "" for c in row]))
                content = "\n".join(parts)
            finally:
                _os.unlink(tmp_path)
        else:
            content = raw.decode("utf-8", errors="replace")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"文件解析失败: {str(e)}")

    return {
        "filename": file.filename, "content": content[:50000],
        "size": len(content),
        "title_hint": file.filename.rsplit(".", 1)[0] if "." in file.filename else file.filename,
    }


# ========== Demo 前端 ==========

@app.get("/demo")
async def demo_page():
    return FileResponse("static/index.html")


# 挂载 static 目录
try:
    app.mount("/static", StaticFiles(directory="static"), name="static")
except Exception:
    pass
