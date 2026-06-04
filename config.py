"""应用配置 — pydantic-settings 集中管理所有可配置项。"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    # ── LLM ──
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_BASE_URL: str | None = None
    LLM_TEMPERATURE: float = 0.3
    LLM_MAX_TOKENS: int = 8192

    # ── 上传 ──
    MAX_UPLOAD_SIZE_MB: int = 20
    ALLOWED_EXTENSIONS: tuple[str, ...] = (".xlsx", ".xls", ".csv")

    # ── 行业基准（基于华韩/瑞丽/朗姿 2022-2024 年报） ──
    BENCHMARK_GROSS_MARGIN: tuple[float, float] = (0.40, 0.50)      # 毛利率正常区间
    BENCHMARK_GROSS_MARGIN_WARN: float = 0.36                       # 毛利率黄色预警
    BENCHMARK_AD_RATIO: tuple[float, float] = (0.06, 0.13)          # 广告费占收入正常区间
    BENCHMARK_AD_RATIO_WARN: float = 0.15                           # 广告费黄色预警
    BENCHMARK_AD_RATIO_CRITICAL: float = 0.18                       # 广告费红色预警
    BENCHMARK_SALARY_RATIO: tuple[float, float] = (0.31, 0.36)      # 薪酬占收入正常区间
    BENCHMARK_SALARY_RATIO_WARN: float = 0.38                       # 薪酬红色预警
    BENCHMARK_PREPAID_RATIO: tuple[float, float] = (0.20, 0.40)     # 预收款/收入正常区间
    BENCHMARK_PREPAID_RATIO_WARN: float = 0.15                      # 预收款偏低预警

    # ── 毛利率瀑布 — 变动标注阈值 ──
    WATERFALL_WARN_PPT: float = 2.0    # YoY 变动超过 2pp 标 ⚠️
    WATERFALL_CRITICAL_PPT: float = 5.0  # YoY 变动超过 5pp 标 🔴

    # ── 预算差异 — 三档阈值（框架值，待行业数据精调） ──
    # 格式: (黄灯%, 红灯%)
    THRESHOLD_TIGHT: tuple[float, float] = (0.10, 0.20)      # 严控科目
    THRESHOLD_SEMI: tuple[float, float] = (0.15, 0.25)       # 半可控科目
    THRESHOLD_LOOSE: tuple[float, float] = (0.20, 0.30)      # 刚需科目
    # 兜底：科目金额 < 收入 1% → 最多标黄
    MINOR_ACCOUNT_THRESHOLD: float = 0.01

    # ── 盈亏平衡 ──
    SAFETY_MARGIN_WARN: float = 0.30    # 安全边际 < 30% 关注
    SAFETY_MARGIN_CRITICAL: float = 0.15  # 安全边际 < 15% 危险

    # ── 预收款消耗率 ──
    PREPAID_CONSUMPTION_WARN: float = 0.30   # 当月划扣/期初预收 > 30% 黄
    PREPAID_CONSUMPTION_CRITICAL: float = 0.50  # > 50% 红

    # ── prompt 目录 ──
    PROMPTS_DIR: str = "prompts"


settings = Settings()
