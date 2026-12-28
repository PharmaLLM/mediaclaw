from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
import uuid

router = APIRouter()


class DoctorProfile(BaseModel):
    id: str
    name: str
    title: str
    hospital: str
    department: str
    specialty: str
    phone: str = ""
    email: str = ""
    wechat: str = ""
    city: str = ""
    level: str = ""
    last_contact: str = ""
    contact_count: int = 0
    tags: List[str] = []
    notes: str = ""
    status: str = "active"
    created_at: str = ""
    updated_at: str = ""


class DoctorProfileCreate(BaseModel):
    name: str = Field(..., min_length=1, description="医生姓名")
    title: str = Field(..., min_length=1, description="职称")
    hospital: str = Field(..., min_length=1, description="医院名称")
    department: str = Field(..., min_length=1, description="科室")
    specialty: str = Field(..., min_length=1, description="专业方向")
    phone: str = Field(default="", description="联系电话")
    email: str = Field(default="", description="邮箱")
    wechat: str = Field(default="", description="微信号")
    city: str = Field(default="", description="城市")
    level: str = Field(default="", description="医院等级")
    tags: List[str] = Field(default_factory=list, description="标签")
    notes: str = Field(default="", description="备注")


class DoctorProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, description="医生姓名")
    title: Optional[str] = Field(default=None, min_length=1, description="职称")
    hospital: Optional[str] = Field(default=None, min_length=1, description="医院名称")
    department: Optional[str] = Field(default=None, min_length=1, description="科室")
    specialty: Optional[str] = Field(default=None, min_length=1, description="专业方向")
    phone: Optional[str] = Field(default=None, description="联系电话")
    email: Optional[str] = Field(default=None, description="邮箱")
    wechat: Optional[str] = Field(default=None, description="微信号")
    city: Optional[str] = Field(default=None, description="城市")
    level: Optional[str] = Field(default=None, description="医院等级")
    tags: Optional[List[str]] = Field(default=None, description="标签")
    notes: Optional[str] = Field(default=None, description="备注")


class OutreachCampaign(BaseModel):
    id: str
    name: str
    type: str
    target_department: str = ""
    target_level: str = ""
    message_template: str = ""
    channels: List[str] = []
    status: str = "draft"
    scheduled_date: str = ""
    sent_count: int = 0
    response_count: int = 0
    created_at: str = ""


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=1, description="活动名称")
    type: str = Field(..., min_length=1, description="活动类型")
    target_department: str = Field(default="", description="目标科室")
    target_level: str = Field(default="", description="目标级别")
    message_template: str = Field(default="", description="消息模板")
    channels: List[str] = Field(default_factory=list, description="渠道")
    scheduled_date: str = Field(default="", description="计划日期")


class CommunicationLog(BaseModel):
    id: str
    doctor_id: str
    doctor_name: str
    type: str
    channel: str
    content: str = ""
    outcome: str = ""
    follow_up_needed: bool = False
    follow_up_date: str = ""
    created_at: str = ""


class CommunicationLogCreate(BaseModel):
    doctor_id: str = Field(..., min_length=1, description="医生ID")
    doctor_name: str = Field(..., min_length=1, description="医生姓名")
    type: str = Field(..., min_length=1, description="沟通类型")
    channel: str = Field(..., min_length=1, description="沟通渠道")
    content: str = Field(default="", description="沟通内容")
    outcome: str = Field(default="", description="沟通结果")
    follow_up_needed: bool = Field(default=False, description="是否需要跟进")
    follow_up_date: str = Field(default="", description="跟进日期")


SAMPLE_DOCTORS = [
    {"id": "D001", "name": "张伟", "title": "主任医师", "hospital": "北京协和医院", "department": "心血管内科", "specialty": "高血压、冠心病", "phone": "138****1234", "email": "", "city": "北京", "level": "三甲", "last_contact": "2024-01-15", "contact_count": 5, "tags": ["心血管", "学术合作"], "status": "active"},
    {"id": "D002", "name": "李娜", "title": "副主任医师", "hospital": "上海华山医院", "department": "内分泌科", "specialty": "糖尿病、甲状腺", "phone": "139****5678", "email": "", "city": "上海", "level": "三甲", "last_contact": "2024-01-12", "contact_count": 3, "tags": ["内分泌", "临床试验"], "status": "active"},
    {"id": "D003", "name": "王强", "title": "主任医师", "hospital": "广州中山大学附属医院", "department": "呼吸内科", "specialty": "哮喘、COPD", "phone": "136****9012", "email": "", "city": "广州", "level": "三甲", "last_contact": "2024-01-10", "contact_count": 8, "tags": ["呼吸", "学术会议"], "status": "active"},
    {"id": "D004", "name": "赵敏", "title": "主治医师", "hospital": "成都华西医院", "department": "肿瘤内科", "specialty": "肺癌、乳腺癌", "phone": "137****3456", "email": "", "city": "成都", "level": "三甲", "last_contact": "2024-01-08", "contact_count": 2, "tags": ["肿瘤", "新药推广"], "status": "active"},
    {"id": "D005", "name": "刘洋", "title": "副主任医师", "hospital": "武汉同济医院", "department": "神经内科", "specialty": "帕金森、癫痫", "phone": "135****7890", "email": "", "city": "武汉", "level": "三甲", "last_contact": "2024-01-05", "contact_count": 4, "tags": ["神经", "患者教育"], "status": "pending"},
]

SAMPLE_CAMPAIGNS = [
    {"id": "C001", "name": "心血管新药学术推广", "type": "学术推广", "target_department": "心血管内科", "target_level": "", "channels": ["短信", "邮件"], "status": "active", "scheduled_date": "2024-01-20", "sent_count": 120, "response_count": 45, "created_at": "2024-01-10"},
    {"id": "C002", "name": "内分泌科室产品更新通知", "type": "产品通知", "target_department": "内分泌科", "target_level": "", "channels": ["微信"], "status": "scheduled", "scheduled_date": "2024-01-25", "sent_count": 0, "response_count": 0, "created_at": "2024-01-12"},
    {"id": "C003", "name": "Q1临床数据分享活动", "type": "数据分享", "target_department": "", "target_level": "主任医师", "channels": ["邮件", "电话"], "status": "draft", "scheduled_date": "2024-02-01", "sent_count": 0, "response_count": 0, "created_at": "2024-01-15"},
]

SAMPLE_COMMUNICATIONS = [
    {"id": "M001", "doctor_id": "D001", "doctor_name": "张伟", "type": "学术资料发送", "channel": "邮件", "content": "发送了最新心血管药物临床研究报告", "outcome": "已阅读", "follow_up_needed": True, "follow_up_date": "2024-01-22", "created_at": "2024-01-15"},
    {"id": "M002", "doctor_id": "D002", "doctor_name": "李娜", "type": "产品咨询回复", "channel": "微信", "content": "回复了关于新药的用药咨询", "outcome": "满意", "follow_up_needed": False, "follow_up_date": "", "created_at": "2024-01-12"},
    {"id": "M003", "doctor_id": "D003", "doctor_name": "王强", "type": "学术会议邀请", "channel": "电话", "content": "邀请参加2月呼吸领域学术研讨会", "outcome": "待确认", "follow_up_needed": True, "follow_up_date": "2024-01-20", "created_at": "2024-01-10"},
]


@router.get("/api/doctor/profiles")
async def get_doctor_profiles(
    limit: int = Query(default=50),
    department: str = Query(default=""),
    city: str = Query(default=""),
    status: str = Query(default="all"),
    keyword: str = Query(default=""),
):
    profiles = SAMPLE_DOCTORS
    if department:
        profiles = [p for p in profiles if department in p.get("department", "")]
    if city:
        profiles = [p for p in profiles if city in p.get("city", "")]
    if status != "all":
        profiles = [p for p in profiles if p.get("status") == status]
    if keyword:
        kw = keyword.lower()
        profiles = [p for p in profiles if kw in p.get("name", "").lower() or kw in p.get("hospital", "").lower() or kw in p.get("department", "").lower()]
    return {"success": True, "data": profiles[:limit]}


@router.get("/api/doctor/profiles/{doctor_id}")
async def get_doctor_profile(doctor_id: str):
    for p in SAMPLE_DOCTORS:
        if p["id"] == doctor_id:
            return {"success": True, "data": p}
    return JSONResponse({"success": False, "error": "Doctor not found"}, status_code=404)


@router.post("/api/doctor/profiles")
async def add_doctor_profile(profile: DoctorProfileCreate):
    new_profile = {
        "id": f"D{str(uuid.uuid4())[:6]}",
        "name": profile.name,
        "title": profile.title,
        "hospital": profile.hospital,
        "department": profile.department,
        "specialty": profile.specialty,
        "phone": profile.phone,
        "email": profile.email,
        "city": profile.city,
        "level": profile.level,
        "last_contact": "",
        "contact_count": 0,
        "tags": profile.tags,
        "status": "active",
        "created_at": datetime.now().strftime("%Y-%m-%d"),
        "updated_at": datetime.now().strftime("%Y-%m-%d"),
    }
    SAMPLE_DOCTORS.append(new_profile)
    return {"success": True, "data": new_profile}


@router.put("/api/doctor/profiles/{doctor_id}")
async def update_doctor_profile(doctor_id: str, profile: DoctorProfileUpdate):
    ALLOWED_FIELDS = {"name", "title", "hospital", "department", "specialty", "phone", "email", "wechat", "city", "level", "tags", "notes"}
    for i, p in enumerate(SAMPLE_DOCTORS):
        if p["id"] == doctor_id:
            update_data = profile.model_dump(exclude_none=True)
            for key in update_data:
                if key in ALLOWED_FIELDS:
                    SAMPLE_DOCTORS[i][key] = update_data[key]
            SAMPLE_DOCTORS[i]["updated_at"] = datetime.now().strftime("%Y-%m-%d")
            return {"success": True, "data": SAMPLE_DOCTORS[i]}
    return JSONResponse({"success": False, "error": "Doctor not found"}, status_code=404)


@router.get("/api/doctor/communications")
async def get_communications(
    doctor_id: str = Query(default=""),
    limit: int = Query(default=50),
):
    logs = SAMPLE_COMMUNICATIONS
    if doctor_id:
        logs = [l for l in logs if l.get("doctor_id") == doctor_id]
    return {"success": True, "data": logs[:limit]}


@router.post("/api/doctor/communications")
async def add_communication(log: CommunicationLogCreate):
    new_log = {
        "id": f"M{str(uuid.uuid4())[:6]}",
        "doctor_id": log.doctor_id,
        "doctor_name": log.doctor_name,
        "type": log.type,
        "channel": log.channel,
        "content": log.content,
        "outcome": log.outcome,
        "follow_up_needed": log.follow_up_needed,
        "follow_up_date": log.follow_up_date,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    SAMPLE_COMMUNICATIONS.insert(0, new_log)
    return {"success": True, "data": new_log}


@router.get("/api/doctor/campaigns")
async def get_campaigns(status: str = Query(default="all"), limit: int = Query(default=50)):
    campaigns = SAMPLE_CAMPAIGNS
    if status != "all":
        campaigns = [c for c in campaigns if c.get("status") == status]
    return {"success": True, "data": campaigns[:limit]}


@router.post("/api/doctor/campaigns")
async def create_campaign(campaign: CampaignCreate):
    new_campaign = {
        "id": f"C{str(uuid.uuid4())[:6]}",
        "name": campaign.name,
        "type": campaign.type,
        "target_department": campaign.target_department,
        "target_level": campaign.target_level,
        "message_template": campaign.message_template,
        "channels": campaign.channels,
        "status": "draft",
        "scheduled_date": campaign.scheduled_date,
        "sent_count": 0,
        "response_count": 0,
        "created_at": datetime.now().strftime("%Y-%m-%d"),
    }
    SAMPLE_CAMPAIGNS.insert(0, new_campaign)
    return {"success": True, "data": new_campaign}


@router.post("/api/doctor/campaigns/{campaign_id}/launch")
async def launch_campaign(campaign_id: str):
    for c in SAMPLE_CAMPAIGNS:
        if c["id"] == campaign_id:
            c["status"] = "active"
            return {"success": True, "message": "Campaign launched"}
    return JSONResponse({"success": False, "error": "Campaign not found"}, status_code=404)


@router.get("/api/doctor/stats")
async def get_doctor_stats():
    total = len(SAMPLE_DOCTORS)
    active = len([d for d in SAMPLE_DOCTORS if d.get("status") == "active"])
    total_interactions = len(SAMPLE_COMMUNICATIONS)
    total_campaigns = len(SAMPLE_CAMPAIGNS)
    active_campaigns = len([c for c in SAMPLE_CAMPAIGNS if c.get("status") == "active"])
    total_sent = sum(c.get("sent_count", 0) for c in SAMPLE_CAMPAIGNS)
    total_responses = sum(c.get("response_count", 0) for c in SAMPLE_CAMPAIGNS)
    
    return {
        "success": True,
        "data": {
            "total_profiles": total,
            "active_doctors": active,
            "interactions_count": total_interactions,
            "total_campaigns": total_campaigns,
            "active_campaigns": active_campaigns,
            "total_sent": total_sent,
            "response_rate": round(total_responses / total_sent * 100, 1) if total_sent > 0 else 0,
        },
    }


@router.get("/api/doctor/departments")
async def get_departments():
    depts = set(d.get("department", "") for d in SAMPLE_DOCTORS if d.get("department"))
    return {"success": True, "data": sorted(depts)}


@router.get("/api/doctor/cities")
async def get_cities():
    cities = set(d.get("city", "") for d in SAMPLE_DOCTORS if d.get("city"))
    return {"success": True, "data": sorted(cities)}
