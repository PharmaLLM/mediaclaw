import sys
import os
import json
import uuid
import random
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DASHSCOPE_API_KEY", "sk-test-placeholder")

from models.database import database, vector_store

NOW = datetime.utcnow()
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
uid = lambda: uuid.uuid4().hex[:8]
ts = lambda dt: dt.isoformat()
rand_days_ago = lambda n: NOW - timedelta(days=random.randint(0, n))
rand_hours_ago = lambda n: NOW - timedelta(hours=random.randint(0, n))

AGENTS = [
    ("patient_agent", "患者互动Agent", "自动回复患者咨询、分析患者情感、管理患者旅程", {"model": "qwen", "max_tokens": 2048}),
    ("content_agent", "内容创作Agent", "生成医药科普内容、管理内容日历、优化内容策略", {"model": "qwen", "max_tokens": 4096}),
    ("compliance_agent", "合规审核Agent", "检查内容合规性、识别违规词汇、管理审核流程", {"model": "qwen", "max_tokens": 2048}),
    ("competitor_agent", "竞品分析Agent", "监控竞品动态、分析市场趋势、生成竞品报告", {"model": "qwen", "max_tokens": 2048}),
    ("pharmacy_agent", "药房运营Agent", "管理药品库存、预测销售趋势、自动补货提醒", {"model": "qwen", "max_tokens": 1024}),
    ("content_optimizer_agent", "内容优化Agent", "优化内容标题和钩子、A/B测试、提升转化率", {"model": "qwen", "max_tokens": 2048}),
    ("hook_agent", "钩子生成Agent", "生成短视频开头钩子、提升完播率和互动率", {"model": "qwen", "max_tokens": 1024}),
    ("dashboard_agent", "数据看板Agent", "汇总运营数据、生成可视化报表、异常告警", {"model": "qwen", "max_tokens": 2048}),
    ("doctor_agent", "医生拜访Agent", "管理医生档案、安排拜访计划、记录拜访结果", {"model": "qwen", "max_tokens": 1024}),
    ("knowledge_agent", "知识库Agent", "管理药品知识库、检索医学文献、提供专业咨询", {"model": "qwen", "max_tokens": 2048}),
    ("general_agent", "通用助手Agent", "处理通用问答、系统管理、跨Agent协调", {"model": "qwen", "max_tokens": 2048}),
]

PLATFORMS_DATA = [
    ("douyin", "抖音", "dk_abc123", "ds_xyz789"),
    ("xiaohongshu", "小红书", "xhk_def456", "xhs_uvw012"),
    ("wechat", "微信", "wk_ghi789", "ws_rst345"),
]

PATIENT_NAMES = [
    "张明华", "李秀英", "王建国", "刘芳", "陈伟",
    "杨静", "赵磊", "黄丽娟", "周强", "吴婷",
    "孙志远", "马晓燕", "朱文博", "胡雪梅", "郭鹏飞",
]

SESSION_STATUSES = ["active", "active", "active", "resolved", "resolved", "pending"]

PATIENT_MSGS_USER = [
    "请问阿莫西林可以和布洛芬一起吃吗？",
    "降压药需要长期服用吗？可以停药吗？",
    "最近血糖控制不太好，需要调整用药吗？",
    "服用头孢后能喝酒吗？",
    "这个药饭前吃还是饭后吃？",
    "孩子发烧38.5度，需要吃退烧药吗？",
    "胰岛素注射部位怎么轮换？",
    "感冒药和抗过敏药能同时服用吗？",
    "胃药需要吃多长时间才能见效？",
    "钙片和维生素D要一起吃吗？",
    "高血压患者饮食要注意什么？",
    "糖尿病患者可以吃水果吗？",
    "抗生素吃几天才能停？",
    "这个药有什么副作用？",
    "孕期能吃这个药吗？",
    "药物过期了还能吃吗？",
    "失眠可以吃安眠药吗？会不会依赖？",
    "骨质疏松需要补什么？",
    "过敏体质用药要注意什么？",
    "肝功能不好用药要注意什么？",
]

PATIENT_MSGS_ASSISTANT = [
    "根据您的描述，阿莫西林和布洛芬可以间隔2小时服用，建议遵医嘱。",
    "降压药通常需要长期规律服用，不可自行停药，建议定期复诊调整方案。",
    "血糖控制不佳时建议及时就医，医生会根据具体情况调整用药方案。",
    "服用头孢类药物期间及停药后7天内严禁饮酒，否则可能发生双硫仑样反应。",
    "该药物建议饭后30分钟服用，以减少对胃部的刺激。",
    "儿童体温超过38.5℃可考虑使用退烧药，建议选择儿童专用剂型。",
    "胰岛素注射部位应轮换，可选择腹部、大腿外侧、上臂等部位，避免同一部位反复注射。",
    "感冒药和抗过敏药成分可能有重叠，建议咨询医生后再决定是否同时服用。",
    "胃药一般需要2-4周见效，具体疗程请遵医嘱。",
    "钙片和维生素D建议一起服用，维生素D可以促进钙的吸收。",
]

PATIENT_MSGS_SYSTEM = [
    "系统提示：检测到患者提及处方药，建议转接医生咨询。",
    "系统提示：患者情绪较为焦虑，建议优先安抚并安排医生跟进。",
    "系统提示：该问题涉及药物相互作用，已标记为高优先级。",
]

TICKET_SUBJECTS = ["用药咨询", "不良反应反馈", "复诊预约", "药物价格咨询", "随访安排", "医保报销问题", "处方续期", "紧急医疗咨询"]
TICKET_PRIORITIES = ["low", "normal", "normal", "high", "urgent"]

CAMPAIGN_DATA = [
    ("心血管健康科普季", "douyin", 50000, "active"),
    ("糖尿病管理月", "xiaohongshu", 35000, "active"),
    ("高血压认知提升周", "wechat", 28000, "active"),
    ("儿童用药安全宣传", "douyin", 42000, "paused"),
    ("春季过敏预防计划", "xiaohongshu", 20000, "completed"),
    ("冬季感冒预防行动", "wechat", 30000, "active"),
]

INVENTORY_DATA = [
    ("阿莫西林胶囊", "DTP药房·朝阳店", 180, 30, "ok"),
    ("布洛芬缓释胶囊", "DTP药房·朝阳店", 95, 25, "ok"),
    ("氨氯地平片", "DTP药房·海淀店", 12, 20, "critical"),
    ("二甲双胍缓释片", "DTP药房·海淀店", 45, 30, "low"),
    ("维生素C片", "社区药房·西城店", 200, 40, "ok"),
    ("头孢克肟分散片", "社区药房·西城店", 8, 15, "critical"),
    ("感冒灵颗粒", "连锁药房·浦东店", 150, 35, "ok"),
    ("健胃消食片", "连锁药房·浦东店", 22, 25, "low"),
    ("碳酸钙D3片", "DTP药房·朝阳店", 88, 20, "ok"),
    ("深海鱼油软胶囊", "DTP药房·海淀店", 5, 10, "critical"),
    ("氯雷他定片", "社区药房·西城店", 60, 20, "ok"),
    ("奥美拉唑肠溶胶囊", "连锁药房·浦东店", 35, 25, "low"),
    ("硝苯地平控释片", "DTP药房·朝阳店", 110, 30, "ok"),
    ("格列美脲片", "DTP药房·海淀店", 18, 20, "low"),
    ("复方甘草片", "社区药房·西城店", 75, 25, "ok"),
    ("蒙脱石散", "连锁药房·浦东店", 3, 15, "critical"),
    ("阿托伐他汀钙片", "DTP药房·朝阳店", 92, 30, "ok"),
    ("胰岛素笔芯", "DTP药房·海淀店", 15, 20, "low"),
]

PRODUCT_DATA = [
    ("阿莫西林胶囊", "抗生素", 25.5, 12.0, "up"),
    ("布洛芬缓释胶囊", "解热镇痛", 18.0, 8.5, "stable"),
    ("氨氯地平片", "心血管", 45.0, 20.0, "up"),
    ("二甲双胍缓释片", "内分泌", 32.0, 15.0, "up"),
    ("头孢克肟分散片", "抗生素", 35.0, 16.0, "down"),
    ("感冒灵颗粒", "感冒用药", 22.0, 10.0, "stable"),
    ("奥美拉唑肠溶胶囊", "消化系统", 38.0, 18.0, "up"),
    ("氯雷他定片", "抗过敏", 28.0, 13.0, "stable"),
    ("阿托伐他汀钙片", "心血管", 65.0, 30.0, "up"),
    ("硝苯地平控释片", "心血管", 52.0, 24.0, "stable"),
    ("碳酸钙D3片", "补钙", 38.0, 18.0, "down"),
    ("深海鱼油软胶囊", "保健品", 88.0, 40.0, "up"),
]

COMPETITOR_NAMES = ["辉瑞普强", "阿斯利康", "罗氏制药", "诺华制药", "默沙东", "赛诺菲", "百济神州", "恒瑞医药", "石药集团", "正大天晴"]

COMPLIANCE_RULES_DATA = [
    ("ADV001", "极限词禁用", "advertising_law", "违禁词", "最|第一|唯一|顶级|极致|最佳", "block", "广告法禁止使用极限词，违反将面临20-100万罚款"),
    ("ADV002", "效果承诺禁止", "advertising_law", "效果承诺", "根治|治愈|100%有效|包治|药到病除", "block", "禁止承诺医疗效果，违反广告法第十六条"),
    ("ADV003", "安全声明禁止", "advertising_law", "安全声明", "无副作用|绝对安全|无毒无害|零风险", "block", "禁止声称无副作用，所有药物均可能有不良反应"),
    ("ADV004", "权威背书禁止", "advertising_law", "权威背书", "国家级|世界级|权威推荐|专家推荐", "warn", "禁止使用权威背书进行宣传"),
    ("ADV005", "比较宣传禁止", "advertising_law", "比较宣传", "优于|领先|超越|更好|最强", "block", "禁止与其他产品进行对比宣传"),
    ("DRG001", "处方药大众宣传禁止", "drug_regulation", "处方药", "处方药|Rx|凭处方购买", "block", "处方药不得在大众媒介进行广告宣传"),
    ("DRG002", "有效率数据禁止", "drug_regulation", "效果数据", "有效率|治愈率|好转率|显效率", "block", "禁止使用未经验证的效果数据"),
    ("DRG003", "患者案例审核", "drug_regulation", "患者宣传", "真实案例|患者现身说法|治愈案例", "review", "患者案例需经严格审核，确保真实性和合规性"),
    ("DRG004", "适应症超范围禁止", "drug_regulation", "超适应症", "还可用于|不仅能|超出说明书", "block", "禁止超适应症宣传，仅可宣传批准适应症"),
    ("MDV001", "医疗器械功效保证", "medical_device", "功效保证", "保证效果|百分百|完全治愈", "block", "医疗器械不得保证功效"),
    ("MDV002", "医疗器械认证声明", "medical_device", "认证声明", "FDA认证|CE认证|国际认证", "warn", "医疗器械认证声明需提供证明文件"),
    ("MDV003", "家用医疗器械风险", "medical_device", "家用设备", "家用|自己操作|无需医生", "review", "家用医疗器械需提示使用风险和注意事项"),
    ("CG001", "医疗建议免责", "content_guideline", "医疗建议", "建议服用|推荐使用|应该吃", "warn", "内容中涉及用药建议需添加免责声明"),
    ("CG002", "儿童用药提示", "content_guideline", "儿童用药", "儿童|小孩|宝宝|婴幼儿", "review", "涉及儿童用药内容需特别标注咨询医生"),
    ("CG003", "孕妇用药提示", "content_guideline", "孕妇用药", "孕妇|怀孕|哺乳期|备孕", "review", "涉及孕妇用药内容需标注咨询医生"),
    ("CG004", "夸大宣传识别", "content_guideline", "夸大宣传", "神奇|奇迹|突破性|革命性", "warn", "识别并标记夸大宣传用语"),
    ("CG005", "价格比较禁止", "content_guideline", "价格比较", "最便宜|最低价|性价比最高", "block", "禁止进行药品价格比较宣传"),
    ("CG006", "替代药品建议禁止", "content_guideline", "替代建议", "可以代替|替代品|平替", "warn", "禁止建议药品替代方案，需由医生判断"),
]

KOL_DATA = [
    ("健康博士张", "头部", "douyin", 5200000, "心血管", ["专业", "科普", "心血管"]),
    ("李医生说药", "头部", "xiaohongshu", 3800000, "内分泌", ["专业", "用药指导", "糖尿病"]),
    ("王主任健康课堂", "腰部", "douyin", 850000, "呼吸系统", ["科普", "呼吸", "哮喘"]),
    ("药师小陈", "腰部", "wechat", 620000, "药学", ["用药安全", "OTC", "科普"]),
    ("营养师刘姐", "腰部", "xiaohongshu", 450000, "营养", ["营养", "保健品", "饮食"]),
    ("骨科赵医生", "尾部", "douyin", 180000, "骨科", ["骨科", "康复", "运动医学"]),
    ("皮肤科孙主任", "头部", "xiaohongshu", 2900000, "皮肤", ["皮肤", "过敏", "护肤"]),
    ("中医养生堂", "腰部", "wechat", 750000, "中医", ["中医", "养生", "中药"]),
    ("儿科黄医生", "尾部", "douyin", 220000, "儿科", ["儿科", "儿童用药", "疫苗"]),
    ("心理健康周老师", "尾部", "xiaohongshu", 150000, "心理", ["心理", "失眠", "焦虑"]),
]

DOCTOR_DATA = [
    ("张伟", "北京协和医院", "心血管内科", "主任医师", "冠心病介入治疗", "华北", "北京"),
    ("李芳", "上海华山医院", "内分泌科", "副主任医师", "糖尿病综合管理", "华东", "上海"),
    ("王强", "广州中山医院", "呼吸内科", "主任医师", "慢阻肺诊治", "华南", "广州"),
    ("刘静", "成都华西医院", "消化内科", "主治医师", "消化内镜诊疗", "西南", "成都"),
    ("陈磊", "武汉同济医院", "骨科", "主任医师", "关节置换手术", "华中", "武汉"),
    ("杨秀英", "北京协和医院", "皮肤科", "副主任医师", "过敏性皮肤病", "华北", "北京"),
    ("赵明", "上海华山医院", "心血管内科", "主任医师", "心力衰竭管理", "华东", "上海"),
    ("黄丽", "广州中山医院", "内分泌科", "主治医师", "甲状腺疾病", "华南", "广州"),
    ("周建国", "南京鼓楼医院", "神经内科", "主任医师", "脑血管病", "华东", "南京"),
    ("吴婷", "杭州邵逸夫医院", "妇产科", "副主任医师", "高危妊娠管理", "华东", "杭州"),
    ("孙志远", "天津医科大学总医院", "呼吸内科", "主任医师", "肺癌早期诊断", "华北", "天津"),
    ("马晓燕", "西安交大一附院", "儿科", "主治医师", "新生儿疾病", "西北", "西安"),
]

TOPIC_DATA = [
    ("高血压日常护理指南", "douyin", "published", "high"),
    ("糖尿病患者饮食建议", "xiaohongshu", "in_progress", "high"),
    ("感冒药正确服用方法", "wechat", "published", "urgent"),
    ("儿童用药安全常识", "douyin", "pending", "normal"),
    ("心血管疾病预防知识", "xiaohongshu", "published", "high"),
    ("骨质疏松症防治指南", "wechat", "in_progress", "normal"),
    ("失眠症的自我调理", "douyin", "pending", "normal"),
    ("过敏性鼻炎应对策略", "xiaohongshu", "published", "high"),
    ("肠胃健康养护贴士", "wechat", "in_progress", "normal"),
    ("慢性病用药注意事项", "douyin", "pending", "urgent"),
    ("孕期用药安全知识", "xiaohongshu", "pending", "high"),
    ("抗生素合理使用科普", "wechat", "in_progress", "high"),
]

SCRIPT_DATA = [
    (1, "3分钟了解高血压", "高血压是最常见的慢性病之一。了解血压正常范围、生活方式干预和药物选择，科学管理血压。", "douyin", "video", "published"),
    (2, "糖尿病饮食红绿灯", "红色食物避免：糖果、甜点、含糖饮料。黄色食物适量：水果、粗粮。绿色食物推荐：蔬菜、豆类。", "xiaohongshu", "infographic", "in_progress"),
    (3, "感冒了该吃什么药", "感冒分为普通感冒和流感。对乙酰氨基酚用于退热，伪麻黄碱缓解鼻塞，注意不随意联合用药。", "wechat", "article", "published"),
    (4, "儿童用药安全须知", "儿童用药需特别注意：按体重计算剂量，选择儿童专用剂型，不使用成人药品减量。", "douyin", "video", "draft"),
    (5, "心脏健康的5个习惯", "健康饮食、适量运动、戒烟限酒、控制体重、定期体检，守护心脏从日常做起。", "xiaohongshu", "video", "review"),
    (6, "骨质疏松早知道", "骨质疏松被称为沉默的杀手，早期无明显症状。建议40岁以上人群定期进行骨密度检查。", "wechat", "article", "draft"),
    (7, "改善睡眠的小技巧", "睡前避免使用电子产品，保持卧室温度适宜，建立固定的睡眠时间，远离失眠困扰。", "douyin", "infographic", "published"),
    (8, "肠胃养护全攻略", "规律饮食，细嚼慢咽，避免辛辣刺激食物。注意食物卫生，不暴饮暴食。", "xiaohongshu", "video", "published"),
    (9, "孕期用药指南", "孕期用药需格外谨慎，FDA妊娠用药分级从A到X，请在医生指导下用药。", "wechat", "video", "in_progress"),
    (10, "抗生素合理使用", "抗生素是治疗细菌感染的重要药物，但滥用会导致耐药性。严格遵医嘱，完成整个疗程。", "douyin", "article", "draft"),
]

TRIGGER_DATA = [
    ("low_compliance_score", 3, {"violation_count": 3}),
    ("negative_sentiment_spike", 7, {"negative_count": 12}),
    ("kol_blacklist_trigger", 1, {"kol_risk_count": 1}),
    ("patient_journey_stall", 5, {"stalled_count": 4}),
    ("content_performance_drop", 2, {"low_engagement_count": 2}),
    ("pharmacy_stock_low", 8, {"low_stock_count": 5}),
]

INTERACTION_PLATFORMS = ["douyin", "xiaohongshu", "wechat"]
INTERACTION_AUTHORS = ["健康小达人", "用药咨询者", "养生爱好者", "宝妈小丽", "慢病患者", "医学生小张", "退休老王", "健身达人", "中医粉丝", "护肤小白"]

INTERACTION_CONTENTS = {
    "positive": [
        "感谢医生的耐心解答，用药后感觉好多了",
        "这个科普视频讲得很清楚，终于明白了降压药不能随便停",
        "随访提醒很及时，按时服药很重要，现在血压控制得很好",
        "感谢平台的专业指导，糖尿病管理有了方向",
        "医生建议很专业，按照医嘱调整了用药方案，血糖稳定了",
        "服用一周后症状明显改善，继续坚持治疗",
        "科普内容很实用，学到了很多健康知识，分享给家人了",
        "医生回复很及时，态度也很好，非常感谢",
        "胰岛素注射技巧讲得很详细，终于学会了正确方法",
        "补钙知识科普很到位，现在知道怎么选钙片了",
    ],
    "neutral": [
        "请问这个药需要空腹服用吗？",
        "想了解这个疾病的日常注意事项",
        "复查时间到了，需要准备什么材料？",
        "这个药有什么副作用需要注意的？",
        "请问周末可以复诊吗？",
        "一天需要服用几次这个药？",
        "饮食方面有什么禁忌吗？",
        "这个药可以和其他药物一起服用吗？",
        "降压药和降糖药能同时吃吗？",
        "体检报告显示血脂偏高，需要吃药吗？",
    ],
    "negative": [
        "吃药后出现不良反应，胃很不舒服怎么办？",
        "等了很久还没人回复，很着急",
        "这个药太贵了，有没有便宜的替代品？",
        "副作用太明显了，头晕恶心想停药",
        "上次随访后没有收到任何回复，很失望",
        "服药后胃部不适，是否正常？",
        "价格太高，医保能报销吗？",
        "病情没有好转，需要换药吗？",
        "网上买的药和医院开的不一样，是不是假药？",
        "吃了两周了完全没有效果，怀疑是假药",
    ],
}


def clear_all():
    print("🗑️  清除现有数据...")
    conn = database._get_conn()
    tables = [
        "agents", "platforms", "patient_sessions", "patient_messages",
        "patient_tickets", "content_campaigns", "content_metrics",
        "pharmacy_inventory", "sales_forecast", "drug_products",
        "competitor_analysis", "competitor_metrics", "compliance_rules",
        "compliance_reviews", "kol_profiles", "kol_contracts",
        "doctor_profiles", "doctor_visits", "content_topics",
        "content_scripts", "content_materials", "content_calendar",
        "workflow_executions", "event_history", "content_attribution",
        "patient_touchpoints", "conversion_events", "attribution_snapshots",
        "approval_requests", "trigger_history",
    ]
    for t in tables:
        conn.execute(f"DELETE FROM {t}")
    conn.commit()
    vconn = vector_store._get_conn()
    for t in ["patient_interactions", "agent_logs", "chat_memory"]:
        vconn.execute(f"DELETE FROM {t}")
    vconn.commit()
    print("  ✅ 数据已清除")


def seed_agents():
    print("📦 插入 agents...")
    conn = database._get_conn()
    for aid, name, desc, cfg in AGENTS:
        conn.execute(
            "INSERT INTO agents (id, name, description, enabled, status, config) VALUES (?, ?, ?, 1, 'running', ?)",
            (aid, name, desc, json.dumps(cfg, ensure_ascii=False))
        )
    conn.commit()
    print(f"  ✅ {len(AGENTS)} 条 agents")


def seed_platforms():
    print("📦 插入 platforms...")
    conn = database._get_conn()
    for pid, name, ak, sk in PLATFORMS_DATA:
        conn.execute(
            "INSERT INTO platforms (id, name, api_key, api_secret, connected, config) VALUES (?, ?, ?, ?, 1, '{}')",
            (pid, name, ak, sk)
        )
    conn.commit()
    print(f"  ✅ {len(PLATFORMS_DATA)} 条 platforms")


def seed_patient_sessions():
    print("📦 插入 patient_sessions + patient_messages + patient_tickets...")
    conn = database._get_conn()
    session_ids = []
    for i, name in enumerate(PATIENT_NAMES):
        sid = f"sess_{uid()}"
        session_ids.append(sid)
        status = random.choice(SESSION_STATUSES)
        conn.execute(
            "INSERT INTO patient_sessions (session_id, patient_name, patient_id, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (sid, name, f"pat_{uid()}", status, ts(rand_days_ago(14)), ts(rand_hours_ago(6)))
        )

    msg_count = 0
    for sid in session_ids:
        n = random.randint(2, 4)
        for j in range(n):
            if j % 3 == 2:
                role, content = "system", random.choice(PATIENT_MSGS_SYSTEM)
            elif j % 2 == 0:
                role, content = "user", random.choice(PATIENT_MSGS_USER)
            else:
                role, content = "assistant", random.choice(PATIENT_MSGS_ASSISTANT)
            ai_reply = "感谢您的咨询，我们会安排医生尽快回复。" if role == "user" else None
            conn.execute(
                "INSERT INTO patient_messages (session_id, role, content, language, ai_suggested_reply, sent, created_at) VALUES (?, ?, ?, 'zh', ?, 1, ?)",
                (sid, role, content, ai_reply, ts(rand_hours_ago(48)))
            )
            msg_count += 1
    while msg_count < 40:
        sid = random.choice(session_ids)
        role = random.choice(["user", "assistant"])
        content = random.choice(PATIENT_MSGS_USER if role == "user" else PATIENT_MSGS_ASSISTANT)
        conn.execute(
            "INSERT INTO patient_messages (session_id, role, content, language, ai_suggested_reply, sent, created_at) VALUES (?, ?, ?, 'zh', ?, 1, ?)",
            (sid, role, content, "感谢您的咨询。" if role == "user" else None, ts(rand_hours_ago(48)))
        )
        msg_count += 1

    for i in range(8):
        sid = random.choice(session_ids)
        conn.execute(
            "INSERT INTO patient_tickets (ticket_id, session_id, subject, priority, status, assigned_to, created_at, resolved_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (f"tkt_{uid()}", sid, random.choice(TICKET_SUBJECTS), random.choice(TICKET_PRIORITIES),
             random.choice(["open", "in_progress", "resolved", "closed"]),
             random.choice(["ai", "doctor_001", "nurse_001"]),
             ts(rand_hours_ago(72)),
             ts(rand_hours_ago(12)) if random.random() > 0.4 else None)
        )
    conn.commit()
    print(f"  ✅ {len(session_ids)} sessions, {msg_count} messages, 8 tickets")
    return session_ids


def seed_content_campaigns():
    print("📦 插入 content_campaigns + content_metrics...")
    conn = database._get_conn()
    campaign_ids = []
    for i, (name, platform, budget, status) in enumerate(CAMPAIGN_DATA):
        cid = f"CC{1001 + i}"
        campaign_ids.append(cid)
        start = (NOW - timedelta(days=random.randint(5, 30))).strftime("%Y-%m-%d")
        end = (NOW + timedelta(days=random.randint(5, 30))).strftime("%Y-%m-%d")
        conn.execute(
            "INSERT INTO content_campaigns (campaign_id, name, platform, budget, status, start_date, end_date) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (cid, name, platform, budget, status, start, end)
        )

    metrics_count = 0
    for cid in campaign_ids:
        for d in range(7):
            date = (NOW - timedelta(days=6 - d)).strftime("%Y-%m-%d")
            imp = random.randint(5000, 120000)
            clicks = random.randint(int(imp * 0.02), int(imp * 0.12))
            spend = round(random.uniform(200, 5000), 2)
            conv = random.randint(5, 80)
            rev = round(conv * random.uniform(30, 150), 2)
            eng = round(random.uniform(1.0, 8.5), 2)
            ctr = round(clicks / imp * 100, 2)
            conn.execute(
                "INSERT INTO content_metrics (campaign_id, date, impressions, clicks, spend, conversions, revenue, engagement_rate, ctr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (cid, date, imp, clicks, spend, conv, rev, eng, ctr)
            )
            metrics_count += 1
    conn.commit()
    print(f"  ✅ {len(campaign_ids)} campaigns, {metrics_count} metrics")
    return campaign_ids


def seed_pharmacy_inventory():
    print("📦 插入 pharmacy_inventory + sales_forecast...")
    conn = database._get_conn()
    product_ids = []
    for i, (name, pharmacy, qty, reorder, status) in enumerate(INVENTORY_DATA):
        pid = f"DRUG{2001 + i}"
        product_ids.append(pid)
        conn.execute(
            "INSERT INTO pharmacy_inventory (product_id, product_name, quantity, reorder_point, pharmacy, last_restocked, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (pid, name, qty, reorder, pharmacy, ts(rand_days_ago(14)), status)
        )

    forecast_count = 0
    top_products = product_ids[:5]
    for pid in top_products:
        for d in range(5):
            fdate = (NOW + timedelta(days=d + 1)).strftime("%Y-%m-%d")
            conn.execute(
                "INSERT INTO sales_forecast (product_id, forecast_date, predicted_sales, confidence) VALUES (?, ?, ?, ?)",
                (pid, fdate, random.randint(80, 500), round(random.uniform(0.72, 0.95), 2))
            )
            forecast_count += 1
    conn.commit()
    print(f"  ✅ {len(INVENTORY_DATA)} inventory, {forecast_count} forecasts")
    return product_ids


def seed_drug_products():
    print("📦 插入 drug_products...")
    conn = database._get_conn()
    product_ids = []
    for i, (name, cat, price, cost, trend) in enumerate(PRODUCT_DATA):
        pid = f"PROD{3001 + i}"
        product_ids.append(pid)
        margin = round((price - cost) / price * 100, 1)
        conn.execute(
            "INSERT INTO drug_products (product_id, name, platform, price, cost, category, rating, reviews_count, sales_trend, profit_margin) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (pid, name, random.choice(["douyin", "xiaohongshu", "wechat"]), price, cost, cat,
             round(random.uniform(3.8, 4.9), 1), random.randint(100, 3000), trend, margin)
        )
    conn.commit()
    print(f"  ✅ {len(PRODUCT_DATA)} drug products")
    return product_ids


def seed_competitor_analysis():
    print("📦 插入 competitor_analysis + competitor_metrics...")
    conn = database._get_conn()
    for i in range(15):
        conn.execute(
            "INSERT INTO competitor_analysis (product_id, competitor_name, competitor_price, competitor_rating, competitor_reviews, analysis_date) VALUES (?, ?, ?, ?, ?, ?)",
            (f"PROD{3001 + random.randint(0, 11)}", random.choice(COMPETITOR_NAMES),
             round(random.uniform(15, 300), 2), round(random.uniform(3.8, 4.9), 1),
             random.randint(200, 12000), ts(rand_days_ago(30)))
        )

    metric_types = ["price_trend", "rating_change", "review_sentiment", "market_share", "social_engagement"]
    for i in range(25):
        mt = random.choice(metric_types)
        cn = random.choice(COMPETITOR_NAMES)
        if mt == "price_trend":
            v = round(random.uniform(-15, 15), 2)
            note = f"价格{'上涨' if v > 0 else '下降'}{abs(v)}%"
        elif mt == "rating_change":
            v = round(random.uniform(-0.3, 0.3), 2)
            note = f"评分{'上升' if v > 0 else '下降'}{abs(v)}"
        elif mt == "review_sentiment":
            v = round(random.uniform(60, 95), 1)
            note = f"好评率{v}%"
        elif mt == "market_share":
            v = round(random.uniform(5, 25), 1)
            note = f"市场份额{v}%"
        else:
            v = round(random.uniform(1000, 50000), 0)
            note = f"社媒互动{int(v)}次"
        conn.execute(
            "INSERT INTO competitor_metrics (competitor_name, metric_type, metric_value, metric_note, record_date) VALUES (?, ?, ?, ?, ?)",
            (cn, mt, v, note, ts(rand_days_ago(30)))
        )
    conn.commit()
    print("  ✅ 15 competitor_analysis, 25 competitor_metrics")


def seed_compliance():
    print("📦 插入 compliance_rules + compliance_reviews...")
    conn = database._get_conn()
    for rule_code, rule_name, rule_type, category, pattern, action_level, desc in COMPLIANCE_RULES_DATA:
        conn.execute(
            "INSERT INTO compliance_rules (rule_code, rule_name, rule_type, category, pattern, action_level, description) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (rule_code, rule_name, rule_type, category, pattern, action_level, desc)
        )

    review_results = ["passed", "passed", "passed", "failed", "pending"]
    risk_levels = ["low", "low", "medium", "high", "critical"]
    for i in range(12):
        result = random.choice(review_results)
        score = round(random.uniform(70, 100) if result == "passed" else random.uniform(30, 69), 1)
        violations = json.dumps(random.sample(["极限词", "效果承诺", "安全声明", "比较宣传", "处方药宣传"], k=random.randint(0, 2)), ensure_ascii=False)
        conn.execute(
            "INSERT INTO compliance_reviews (content_id, review_stage, reviewer_id, review_result, review_note, violations, risk_level, compliance_score, submitted_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (f"content_{uid()}", random.choice(["ai_precheck", "human_review", "completed"]),
             random.choice(["ai_checker", "reviewer_001", "reviewer_002"]), result,
             random.choice(["内容合规", "发现轻微违规词", "需要修改后重新审核", "存在严重合规问题", "审核中"]),
             violations, random.choice(risk_levels), score,
             ts(rand_hours_ago(48)), ts(rand_hours_ago(12)) if result != "pending" else None)
        )
    conn.commit()
    print(f"  ✅ {len(COMPLIANCE_RULES_DATA)} rules, 12 reviews")


def seed_kol():
    print("📦 插入 kol_profiles + kol_contracts...")
    conn = database._get_conn()
    kol_ids = []
    for i, (username, level, platform, fans, cat, tags) in enumerate(KOL_DATA):
        kid = f"KOL{4001 + i}"
        kol_ids.append(kid)
        conn.execute(
            "INSERT INTO kol_profiles (kol_id, username, level, platform, fans_count, category, tags, cooperation_rate, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (kid, username, level, platform, fans, cat, json.dumps(tags, ensure_ascii=False),
             round(random.uniform(0.15, 0.85), 2), random.choice(["active", "active", "active", "blacklisted"]))
        )

    contract_statuses = ["active", "active", "pending", "completed"]
    for i in range(6):
        conn.execute(
            "INSERT INTO kol_contracts (contract_id, kol_id, start_date, end_date, budget, deliverables, status, signed_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (f"CTR{5001 + i}", random.choice(kol_ids),
             (NOW - timedelta(days=random.randint(0, 60))).strftime("%Y-%m-%d"),
             (NOW + timedelta(days=random.randint(30, 180))).strftime("%Y-%m-%d"),
             round(random.uniform(10000, 100000), 2),
             json.dumps(random.sample(["科普视频", "直播讲座", "文章撰写", "患教活动", "产品测评"], k=random.randint(1, 3)), ensure_ascii=False),
             random.choice(contract_statuses), random.choice(["市场部", "医学部"]))
        )
    conn.commit()
    print(f"  ✅ {len(KOL_DATA)} KOL profiles, 6 contracts")
    return kol_ids


def seed_doctors():
    print("📦 插入 doctor_profiles + doctor_visits...")
    conn = database._get_conn()
    doctor_ids = []
    for i, (name, hospital, dept, title, spec, region, city) in enumerate(DOCTOR_DATA):
        did = f"DOC{5001 + i}"
        doctor_ids.append(did)
        conn.execute(
            "INSERT INTO doctor_profiles (doctor_id, name, hospital, department, title, specialty, region, city, tags, influence_score, engagement_score, compliance_score, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
            (did, name, hospital, dept, title, spec, region, city,
             json.dumps(random.sample(["学术推广", "临床合作", "KOL", "意见领袖"], k=2), ensure_ascii=False),
             round(random.uniform(35, 95), 1), round(random.uniform(25, 90), 1), round(random.uniform(80, 100), 1))
        )

    visit_types = ["拜访", "学术会议", "电话咨询", "线上会议", "邮件沟通"]
    visit_results = [
        "医生对产品表示兴趣，约定下次拜访",
        "参加了学术会议，了解最新研究进展",
        "讨论了临床用药经验，医生反馈良好",
        "医生提出了一些问题，已记录并跟进",
        "介绍了产品最新临床数据，医生认可",
    ]
    for i in range(15):
        conn.execute(
            "INSERT INTO doctor_visits (doctor_id, visit_type, content, follow_up_date, conducted_by, result) VALUES (?, ?, ?, ?, ?, ?)",
            (random.choice(doctor_ids), random.choice(visit_types),
             f"{random.choice(['拜访', '线上沟通'])}：讨论产品临床应用及学术进展",
             ts(NOW + timedelta(days=random.randint(1, 30))) if random.random() > 0.4 else None,
             random.choice(["代表A", "代表B", "医学部"]), random.choice(visit_results))
        )
    conn.commit()
    print(f"  ✅ {len(DOCTOR_DATA)} doctors, 15 visits")
    return doctor_ids


def seed_content_pipeline():
    print("📦 插入 content_topics + scripts + materials + calendar...")
    conn = database._get_conn()
    topic_ids = []
    for topic, platform, status, priority in TOPIC_DATA:
        conn.execute(
            "INSERT INTO content_topics (topic, platform, status, priority) VALUES (?, ?, ?, ?)",
            (topic, platform, status, priority)
        )
        cursor = conn.execute("SELECT last_insert_rowid()")
        topic_ids.append(cursor.fetchone()[0])

    script_ids = []
    for topic_id, title, content, platform, fmt, status in SCRIPT_DATA:
        conn.execute(
            "INSERT INTO content_scripts (topic_id, title, content, platform, format, status) VALUES (?, ?, ?, ?, ?, ?)",
            (topic_ids[topic_id - 1] if topic_id - 1 < len(topic_ids) else topic_ids[0], title, content, platform, fmt, status)
        )
        cursor = conn.execute("SELECT last_insert_rowid()")
        script_ids.append(cursor.fetchone()[0])

    mat_types = ["image", "video", "audio", "document"]
    mat_descs = ["产品宣传图片", "科普视频素材", "专家讲座音频", "临床研究报告", "患者教育海报", "动画演示视频", "用药指导录音", "药物说明书"]
    for i in range(8):
        conn.execute(
            "INSERT INTO content_materials (script_id, material_type, url, description, status) VALUES (?, ?, ?, ?, ?)",
            (random.choice(script_ids), random.choice(mat_types),
             f"/media/material_{i + 1}.{random.choice(['jpg', 'mp4', 'mp3', 'pdf'])}",
             mat_descs[i], random.choice(["pending", "ready", "used"]))
        )

    for i in range(10):
        scheduled = NOW + timedelta(days=random.randint(-2, 14))
        published = ts(scheduled - timedelta(hours=random.randint(1, 6))) if scheduled < NOW else None
        conn.execute(
            "INSERT INTO content_calendar (script_id, platform, scheduled_at, status, published_at) VALUES (?, ?, ?, ?, ?)",
            (random.choice(script_ids), random.choice(["douyin", "xiaohongshu", "wechat"]),
             ts(scheduled), random.choice(["scheduled", "scheduled", "published", "draft"]), published)
        )
    conn.commit()
    print(f"  ✅ {len(TOPIC_DATA)} topics, {len(SCRIPT_DATA)} scripts, 8 materials, 10 calendar")


def seed_workflow_executions():
    print("📦 插入 workflow_executions...")
    conn = database._get_conn()
    workflows = [
        ("合规审核流程", "自动审核发布内容合规性", "content_published", "completed"),
        ("患者负面反馈处理", "处理患者负面反馈并生成回复", "patient_negative", "completed"),
        ("库存预警流程", "低库存自动补货提醒", "stock_low", "running"),
        ("KOL风险评估", "评估KOL合作风险", "kol_risk_alert", "pending"),
        ("内容优化流程", "根据数据优化内容策略", "content_performance_drop", "failed"),
        ("竞品监控流程", "监控竞品价格和评分变化", "competitor_price_change", "completed"),
    ]
    for i, (name, desc, trigger, status) in enumerate(workflows):
        wid = uid()
        now_t = time.time()
        conn.execute(
            "INSERT INTO workflow_executions (id, name, description, trigger, status, steps_json, context_json, error, created_at, started_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (wid, name, desc, trigger, status,
             json.dumps([{"step": j, "name": f"步骤{j + 1}", "status": "completed"} for j in range(3)], ensure_ascii=False),
             json.dumps({"trigger": trigger}, ensure_ascii=False),
             "" if status != "failed" else "执行超时",
             now_t - random.randint(1000, 10000),
             now_t - random.randint(500, 5000) if status != "pending" else 0,
             now_t - random.randint(100, 1000) if status in ("completed", "failed") else 0)
        )
    conn.commit()
    print(f"  ✅ {len(workflows)} workflow executions")


def seed_event_history():
    print("📦 插入 event_history...")
    conn = database._get_conn()
    events = [
        ("comment_scraped", "scraper", {"platform": "douyin", "count": 156}),
        ("ai_reply_generated", "patient_agent", {"session_id": "sess_abc", "sentiment": "positive"}),
        ("ad_optimization", "content_optimizer_agent", {"campaign_id": "CC1001", "ctr_improvement": 0.03}),
        ("inventory_alert", "pharmacy_agent", {"product": "氨氯地平片", "quantity": 12}),
        ("content_generated", "content_agent", {"topic": "高血压日常护理", "platform": "douyin"}),
        ("compliance_check", "compliance_agent", {"content_id": "content_xyz", "result": "passed"}),
        ("comment_scraped", "scraper", {"platform": "xiaohongshu", "count": 89}),
        ("ai_reply_generated", "patient_agent", {"session_id": "sess_def", "sentiment": "negative"}),
        ("ad_optimization", "content_optimizer_agent", {"campaign_id": "CC1002", "ctr_improvement": 0.01}),
        ("inventory_alert", "pharmacy_agent", {"product": "深海鱼油软胶囊", "quantity": 5}),
        ("content_generated", "content_agent", {"topic": "糖尿病饮食建议", "platform": "xiaohongshu"}),
        ("compliance_check", "compliance_agent", {"content_id": "content_uvw", "result": "failed"}),
        ("comment_scraped", "scraper", {"platform": "wechat", "count": 42}),
        ("ai_reply_generated", "patient_agent", {"session_id": "sess_ghi", "sentiment": "neutral"}),
        ("ad_optimization", "content_optimizer_agent", {"campaign_id": "CC1003", "ctr_improvement": 0.05}),
    ]
    for event_type, source, data in events:
        conn.execute(
            "INSERT INTO event_history (event_type, source, data_json, event_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (event_type, source, json.dumps(data, ensure_ascii=False), f"evt_{uid()}", time.time() - random.randint(100, 10000))
        )
    conn.commit()
    print(f"  ✅ {len(events)} events")


def seed_attribution(campaign_ids, kol_ids):
    print("📦 插入 content_attribution + touchpoints + conversions + snapshots...")
    conn = database._get_conn()
    patient_ids = [f"PAT_{i:04d}" for i in range(1, 21)]
    content_ids = [f"CONTENT_{i:04d}" for i in range(1, 16)]
    channels = ["douyin", "xiaohongshu", "wechat"]
    models = ["last_touch", "first_touch", "linear", "time_decay"]
    touchpoint_types = ["view", "click", "interact", "inquire"]
    conversion_types = ["registration", "first_purchase", "repeat_purchase", "consultation"]

    for i in range(30):
        conn.execute(
            "INSERT INTO content_attribution (content_id, campaign_id, kol_id, attribution_model, touchpoint_order, attribution_weight, conversions_attributed, revenue_attributed, patient_id, channel) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (random.choice(content_ids), random.choice(campaign_ids) if campaign_ids else None,
             random.choice(kol_ids) if kol_ids else None, random.choice(models),
             random.randint(0, 3), round(random.uniform(0.1, 1.0), 2),
             random.randint(0, 15), round(random.uniform(50, 2000), 2),
             random.choice(patient_ids), random.choice(channels))
        )

    for i in range(50):
        conn.execute(
            "INSERT INTO patient_touchpoints (patient_id, content_id, kol_id, channel, platform, touchpoint_type, timestamp, session_id, metadata) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (random.choice(patient_ids), random.choice(content_ids),
             random.choice(kol_ids) if kol_ids and random.random() > 0.5 else None,
             random.choice(channels), random.choice(["抖音", "小红书", "微信"]),
             random.choice(touchpoint_types), ts(rand_hours_ago(720)),
             f"SESSION_{uid()}", json.dumps({"source": "seed"}, ensure_ascii=False))
        )

    for i in range(20):
        conv_type = random.choice(conversion_types)
        value = round(random.uniform(50, 500), 2) if "purchase" in conv_type else 0
        conn.execute(
            "INSERT INTO conversion_events (patient_id, conversion_type, value, product_id, pharmacy_id, attributed_content_ids, attributed_channel, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (random.choice(patient_ids), conv_type, value,
             f"PROD{3001 + random.randint(0, 11)}", f"PHARM{random.randint(1, 5):02d}",
             json.dumps(random.sample(content_ids, k=random.randint(1, 3))), random.choice(channels),
             ts(rand_hours_ago(720)))
        )

    for d in range(12):
        snap_date = (NOW - timedelta(days=11 - d)).strftime("%Y-%m-%d")
        for model in random.sample(models, k=2):
            for channel in random.sample(channels, k=2):
                conn.execute(
                    "INSERT INTO attribution_snapshots (snapshot_date, model_type, channel, content_id, total_conversions, total_revenue, attribution_share, metadata) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (snap_date, model, channel, random.choice(content_ids),
                     random.randint(5, 50), round(random.uniform(500, 10000), 2),
                     round(random.uniform(0.05, 0.4), 2),
                     json.dumps({"source": "seed"}, ensure_ascii=False))
                )
    conn.commit()
    print("  ✅ 30 attribution, 50 touchpoints, 20 conversions, 12 snapshots")


def seed_approval_requests():
    print("📦 插入 approval_requests...")
    conn = database._get_conn()
    approvals = [
        ("patient_agent", "auto_reply", "自动回复患者负面评论", {"session_id": "sess_abc"}, "medium"),
        ("content_agent", "publish_content", "发布高血压科普视频", {"content_id": "content_001"}, "low"),
        ("compliance_agent", "block_content", "拦截违规内容发布", {"content_id": "content_002", "violations": ["极限词"]}, "high"),
        ("pharmacy_agent", "reorder_stock", "自动补货氨氯地平片", {"product_id": "DRUG2003", "quantity": 100}, "medium"),
        ("content_optimizer_agent", "adjust_budget", "调整广告投放预算", {"campaign_id": "CC1001", "new_budget": 60000}, "high"),
    ]
    for i, (agent, action_type, desc, params, risk) in enumerate(approvals):
        status = "pending" if i < 2 else random.choice(["approved", "rejected", "pending"])
        now_t = time.time()
        conn.execute(
            "INSERT INTO approval_requests (id, agent, action_type, description, params, risk_level, status, created_at, resolved_at, resolved_by, resolution_note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid(), agent, action_type, desc, json.dumps(params, ensure_ascii=False), risk, status,
             now_t - random.randint(100, 10000),
             now_t - random.randint(50, 5000) if status != "pending" else 0,
             "admin" if status != "pending" else "",
             "已批准" if status == "approved" else ("已拒绝" if status == "rejected" else ""))
        )
    conn.commit()
    print(f"  ✅ {len(approvals)} approval requests")


def seed_trigger_history():
    print("📦 插入 trigger_history...")
    conn = database._get_conn()
    for name, count, data in TRIGGER_DATA:
        conn.execute(
            "INSERT INTO trigger_history (trigger_name, last_triggered_at, trigger_count, last_data, is_active, last_value) VALUES (?, ?, ?, ?, ?, ?)",
            (name, ts(rand_hours_ago(6)), count, json.dumps(data, ensure_ascii=False), 1 if count > 0 else 0, count)
        )
    conn.commit()
    print(f"  ✅ {len(TRIGGER_DATA)} trigger history records")


def seed_vector_data():
    print("📦 插入 VectorStore 数据 (patient_interactions + agent_logs + chat_memory)...")
    sentiments = ["positive", "neutral", "negative"]
    count_interactions = 0
    for i in range(60):
        sentiment = random.choice(sentiments)
        content = random.choice(INTERACTION_CONTENTS[sentiment])
        replied = random.random() > 0.6
        reply_draft = None
        if replied:
            reply_draft = random.choice([
                "感谢您的反馈，我们会安排医生尽快回复。",
                "已记录您的情况，建议及时就医咨询。",
                "感谢您的信任，我们会持续改进服务。",
                "已为您转接专业医生，请稍候。",
            ])
        interaction = {
            "id": f"int_{uid()}",
            "platform": random.choice(INTERACTION_PLATFORMS),
            "author": random.choice(INTERACTION_AUTHORS),
            "content": content,
            "language": "zh",
            "sentiment": sentiment,
            "timestamp": ts(rand_hours_ago(720)),
            "replied": replied,
            "reply_draft": reply_draft,
        }
        vector_store.insert_patient_interaction(interaction)
        count_interactions += 1

    agent_ids = ["patient_agent", "content_agent", "compliance_agent", "competitor_agent", "pharmacy_agent", "doctor_agent"]
    actions = ["analyze_sentiment", "generate_content", "check_compliance", "monitor_competitor", "check_inventory", "schedule_visit"]
    statuses = ["success", "success", "success", "failed", "partial"]
    for i in range(20):
        vector_store.log_agent_action(
            agent_id=random.choice(agent_ids),
            action=random.choice(actions),
            status=random.choice(statuses),
            detail=f"执行{random.choice(['成功', '成功', '失败'])}：处理{random.randint(1, 100)}条数据"
        )

    session_ids = [f"chat_session_{i}" for i in range(3)]
    chat_contents = [
        "请帮我分析一下最近的患者反馈",
        "生成一篇关于高血压的科普文章",
        "检查一下这篇内容是否合规",
        "推荐几个合适的KOL进行合作",
        "查询最近的药房库存情况",
        "好的，我来为您分析最新数据",
        "已为您生成内容草稿，请查看",
        "检测发现3处疑似违规内容",
        "根据您的需求，推荐以下5位KOL",
        "当前库存情况良好，暂无缺货风险",
    ]
    for i in range(10):
        vector_store.save_chat_message(
            session_id=random.choice(session_ids),
            role=random.choice(["user", "assistant"]),
            content=chat_contents[i]
        )
    print(f"  ✅ {count_interactions} interactions, 20 agent_logs, 10 chat_memory")


def seed_all():
    print("=" * 60)
    print("  MediaClaw 医药新媒体平台 - 演示数据填充")
    print("=" * 60)
    clear_all()
    seed_agents()
    seed_platforms()
    session_ids = seed_patient_sessions()
    campaign_ids = seed_content_campaigns()
    product_ids = seed_pharmacy_inventory()
    drug_product_ids = seed_drug_products()
    seed_competitor_analysis()
    seed_compliance()
    kol_ids = seed_kol()
    doctor_ids = seed_doctors()
    seed_content_pipeline()
    seed_workflow_executions()
    seed_event_history()
    seed_attribution(campaign_ids, kol_ids)
    seed_approval_requests()
    seed_trigger_history()
    seed_vector_data()
    print("=" * 60)
    print("  ✅ 演示数据填充完成!")
    print("=" * 60)


if __name__ == "__main__":
    seed_all()
