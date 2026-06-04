"""科目映射 — 标准财务报表科目 → 管理会计科目。

流程：精确匹配 → 模糊（同义词）匹配 → 标记未识别（供人工确认 + LLM 兜底）
"""
from difflib import SequenceMatcher
from models import (
    RawAccountRow, ColumnMapping, AccountMapping, MappedAccount,
    MappingResult, AccountType, ControllabilityTier, MatchMethod,
)

# ═══════════════════════════════════════════
# 标准科目 → 管理科目 对照表
# ═══════════════════════════════════════════
#
# 格式: (标准大类, 标准科目名, 管理编码, 管理中文名, AccountType, ControllabilityTier)
#
# 说明：
#   - 标准科目名按财政部统一科目名称编写，覆盖常见科目
#   - 管理编码按分析模块归类（ADVERTISING / SALARY / MATERIAL / …）
#   - 未覆盖的科目由人工确认或 LLM 兜底

STANDARD_TO_MANAGEMENT_MAP: list[AccountMapping] = [
    # ── 收入类 ──
    AccountMapping(
        standard_category="营业收入",
        standard_sub_name="营业收入",
        management_code="REVENUE",
        management_name="营业总收入",
        account_type=AccountType.REVENUE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="营业收入",
        standard_sub_name="主营业务收入",
        management_code="REVENUE_MAIN",
        management_name="主营业务收入",
        account_type=AccountType.REVENUE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="营业收入",
        standard_sub_name="其他业务收入",
        management_code="REVENUE_OTHER",
        management_name="其他业务收入",
        account_type=AccountType.REVENUE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),

    # ── 成本类 ──
    AccountMapping(
        standard_category="营业成本",
        standard_sub_name="营业成本",
        management_code="COST",
        management_name="营业成本",
        account_type=AccountType.COST,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="营业成本",
        standard_sub_name="主营业务成本",
        management_code="COST",
        management_name="主营业务成本",
        account_type=AccountType.COST,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="营业成本",
        standard_sub_name="材料成本",
        management_code="MATERIAL_COST",
        management_name="材料成本",
        account_type=AccountType.COST,
        controllability_tier=ControllabilityTier.SEMI,
    ),

    # ── 税金 ──
    AccountMapping(
        standard_category="税金及附加",
        standard_sub_name="税金及附加",
        management_code="TAX_SURCHARGE",
        management_name="税金及附加",
        account_type=AccountType.TAX,
        controllability_tier=ControllabilityTier.LOOSE,
    ),

    # ── 销售费用 ──
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="广告费",
        management_code="ADVERTISING",
        management_name="广告宣传费",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.TIGHT,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="业务宣传费",
        management_code="ADVERTISING",
        management_name="广告宣传费",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.TIGHT,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="推广费",
        management_code="ADVERTISING",
        management_name="广告宣传费",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.TIGHT,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="网络推广费",
        management_code="ADVERTISING",
        management_name="广告宣传费",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.TIGHT,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="销售人员薪酬",
        management_code="SALARY_SALES",
        management_name="销售人员薪酬",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="销售提成",
        management_code="SALARY_SALES_COMMISSION",
        management_name="销售提成",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="销售部门工资",
        management_code="SALARY_SALES",
        management_name="销售人员薪酬",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="销售服务费",
        management_code="SELLING_SERVICE",
        management_name="销售服务费",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="差旅费",
        management_code="SELLING_TRAVEL",
        management_name="差旅费",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="业务招待费",
        management_code="SELLING_ENTERTAINMENT",
        management_name="业务招待费",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.TIGHT,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="折旧费",
        management_code="SELLING_DEPRECIATION",
        management_name="折旧费",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="装修费",
        management_code="SELLING_RENOVATION",
        management_name="装修费",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),

    # ── 管理费用 ──
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="管理人员薪酬",
        management_code="SALARY_ADMIN",
        management_name="管理人员薪酬",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="管理工资",
        management_code="SALARY_ADMIN",
        management_name="管理人员薪酬",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="办公费",
        management_code="ADMIN_OFFICE",
        management_name="办公费",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="租金",
        management_code="ADMIN_RENT",
        management_name="租金",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="物业费",
        management_code="ADMIN_PROPERTY",
        management_name="物业费",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="折旧费",
        management_code="ADMIN_DEPRECIATION",
        management_name="折旧费",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="摊销",
        management_code="ADMIN_AMORTIZATION",
        management_name="摊销费",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="咨询费",
        management_code="ADMIN_CONSULTING",
        management_name="咨询费",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="中介费",
        management_code="ADMIN_AGENCY",
        management_name="中介机构费",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="差旅费",
        management_code="ADMIN_TRAVEL",
        management_name="差旅费",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="业务招待费",
        management_code="ADMIN_ENTERTAINMENT",
        management_name="业务招待费",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.TIGHT,
    ),
    AccountMapping(
        standard_category="管理费用",
        standard_sub_name="水电费",
        management_code="ADMIN_UTILITIES",
        management_name="水电费",
        account_type=AccountType.ADMIN_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),

    # ── 财务费用 ──
    AccountMapping(
        standard_category="财务费用",
        standard_sub_name="利息费用",
        management_code="FINANCE_INTEREST",
        management_name="利息费用",
        account_type=AccountType.FINANCE_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),
    AccountMapping(
        standard_category="财务费用",
        standard_sub_name="利息支出",
        management_code="FINANCE_INTEREST",
        management_name="利息费用",
        account_type=AccountType.FINANCE_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),
    AccountMapping(
        standard_category="财务费用",
        standard_sub_name="手续费",
        management_code="FINANCE_FEE",
        management_name="银行手续费",
        account_type=AccountType.FINANCE_EXPENSE,
        controllability_tier=ControllabilityTier.LOOSE,
    ),
    AccountMapping(
        standard_category="财务费用",
        standard_sub_name="利息收入",
        management_code="FINANCE_INTEREST_INCOME",
        management_name="利息收入",
        account_type=AccountType.OTHER_INCOME,
        controllability_tier=ControllabilityTier.LOOSE,
    ),

    # ── 医美专用 ──
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="平台服务费",
        management_code="PLATFORM_FEE",
        management_name="平台服务费（新氧/美团等）",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="营业成本",
        standard_sub_name="医护薪酬",
        management_code="SALARY_MEDICAL",
        management_name="医护人员薪酬",
        account_type=AccountType.COST,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="营业成本",
        standard_sub_name="医护人员工资",
        management_code="SALARY_MEDICAL",
        management_name="医护人员薪酬",
        account_type=AccountType.COST,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="销售费用",
        standard_sub_name="渠道佣金",
        management_code="CHANNEL_COMMISSION",
        management_name="渠道佣金",
        account_type=AccountType.SELLING_EXPENSE,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="营业成本",
        standard_sub_name="耗材",
        management_code="CONSUMABLES",
        management_name="医疗耗材",
        account_type=AccountType.COST,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="营业成本",
        standard_sub_name="材料耗用",
        management_code="CONSUMABLES",
        management_name="医疗耗材",
        account_type=AccountType.COST,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="营业成本",
        standard_sub_name="药品",
        management_code="CONSUMABLES",
        management_name="医疗耗材/药品",
        account_type=AccountType.COST,
        controllability_tier=ControllabilityTier.SEMI,
    ),

    # ── 预收款（资产负债表科目） ──
    AccountMapping(
        standard_category="预收款项",
        standard_sub_name="预收款项",
        management_code="PREPAID",
        management_name="预收款项（充值余额）",
        account_type=AccountType.PREPAID,
        controllability_tier=ControllabilityTier.SEMI,
    ),
    AccountMapping(
        standard_category="合同负债",
        standard_sub_name="合同负债",
        management_code="PREPAID",
        management_name="预收款项（充值余额）",
        account_type=AccountType.PREPAID,
        controllability_tier=ControllabilityTier.SEMI,
    ),
]

# ═══════════════════════════════════════════
# 同义词映射（模糊匹配用）
# ═══════════════════════════════════════════

SYNONYMS_MAP: dict[str, list[str]] = {
    "广告费": ["广告", "宣传费", "推广", "市场费", "营销费", "品牌费"],
    "薪酬": ["工资", "薪资", "人工", "人力成本", "人员费用", "劳务费", "奖金", "提成"],
    "租金": ["房租", "租赁费", "场地费", "房屋租赁"],
    "差旅费": ["差旅", "出差费", "交通费", "出行"],
    "折旧费": ["折旧", "累计折旧"],
    "摊销": ["摊销", "长期待摊", "无形资产摊销"],
    "业务招待费": ["招待", "应酬", "宴请", "接待费"],
    "办公费": ["办公", "文具", "打印", "快递", "邮费"],
    "水电费": ["水电", "电费", "水费", "能源"],
    "咨询费": ["咨询", "顾问", "服务费-咨询"],
    "利息": ["利息", "贷款利息", "借款利息", "融资利息"],
    "手续费": ["银行手续费", "汇款手续费", "账户管理费"],
    "耗材": ["材料", "耗材", "药品", "试剂", "器械"],
    "佣金": ["渠道佣金", "返佣", "推荐费", "转介绍"],
    "平台服务费": ["平台", "新氧", "美团", "大众点评", "天猫"],
}

# 同义词 → 标准科目名（反向索引，启动时构建）
_synonym_to_standard: dict[str, str] = {}
for _standard, _syns in SYNONYMS_MAP.items():
    for _s in _syns:
        _synonym_to_standard[_s] = _standard
    _synonym_to_standard[_standard] = _standard  # 自己也算


# ═══════════════════════════════════════════
# 公开 API
# ═══════════════════════════════════════════

def build_index() -> dict[str, list[AccountMapping]]:
    """构建按标准科目名索引的映射表（加速精确查找）。"""
    index: dict[str, list[AccountMapping]] = {}
    for m in STANDARD_TO_MANAGEMENT_MAP:
        key = m.standard_sub_name.strip()
        index.setdefault(key, []).append(m)
    return index


# 全局索引
_MAP_INDEX = build_index()


def map_accounts(rows: list[RawAccountRow]) -> MappingResult:
    """对解析出的科目行执行映射。

    匹配顺序：精确名匹配 → 同义词匹配 → 未识别
    未识别的交给 LLM + 人工确认。
    """
    mapped: list[MappedAccount] = []
    unrecognized: list[MappedAccount] = []

    for row in rows:
        ma = _map_single(row)
        if ma.mapping is not None:
            mapped.append(ma)
        else:
            unrecognized.append(ma)

    return MappingResult(
        mapped=mapped,
        unrecognized=unrecognized,
        total_accounts=len(rows),
        recognized_count=len(mapped),
    )


def map_single_account(row: RawAccountRow, user_mapping: AccountMapping | None = None
                       ) -> MappedAccount:
    """单科目映射（供人工确认界面使用）。"""
    if user_mapping is not None:
        return MappedAccount(
            raw=row,
            mapping=user_mapping,
            match_method=MatchMethod.MANUAL,
            user_override=True,
        )
    return _map_single(row)


# ═══════════════════════════════════════════
# 内部实现
# ═══════════════════════════════════════════

def _map_single(row: RawAccountRow) -> MappedAccount:
    name = row.sub_name.strip()

    # 1) 精确匹配
    exact = _exact_match(name)
    if exact:
        return MappedAccount(raw=row, mapping=exact, match_method=MatchMethod.EXACT)

    # 2) 同义词模糊匹配
    fuzzy = _synonym_match(name)
    if fuzzy:
        return MappedAccount(raw=row, mapping=fuzzy, match_method=MatchMethod.FUZZY)

    # 3) 未识别
    return MappedAccount(raw=row, mapping=None, match_method=MatchMethod.MANUAL)


def _exact_match(name: str) -> AccountMapping | None:
    """精确匹配：科目名完全相等。"""
    candidates = _MAP_INDEX.get(name)
    if candidates:
        return candidates[0]
    return None


def _synonym_match(name: str) -> AccountMapping | None:
    """同义词匹配：查 synonym → 标准名，再查映射表。"""
    # 看 name 中包含哪些同义词
    for syn, standard in _synonym_to_standard.items():
        if syn in name:
            candidates = _MAP_INDEX.get(standard)
            if candidates:
                return candidates[0]

    # 序列比配兜底：name 与所有标准科目名做相似度比较
    best_score = 0.0
    best_match: AccountMapping | None = None
    for standard, candidates in _MAP_INDEX.items():
        score = SequenceMatcher(None, name, standard).ratio()
        # 对于较短的名称，包含关系也是强信号
        if (standard in name or name in standard) and len(name) >= 2 and len(standard) >= 2:
            score = max(score, 0.85)
        if score > best_score and score >= 0.75:
            best_score = score
            best_match = candidates[0]

    return best_match


def get_unrecognized_suggestions(unrecognized: list[MappedAccount]) -> list[dict]:
    """为未识别科目生成供 LLM 或人工参考的建议列表。"""
    suggestions = []
    for ma in unrecognized:
        name = ma.raw.sub_name.strip()
        # 对所有标准名打分
        scored = []
        for m in STANDARD_TO_MANAGEMENT_MAP:
            score = SequenceMatcher(None, name, m.standard_sub_name).ratio()
            if m.standard_sub_name in name or name in m.standard_sub_name:
                score = max(score, 0.85)
            if score >= 0.5:
                scored.append((score, m))
        scored.sort(key=lambda x: -x[0])
        suggestions.append({
            "raw_name": name,
            "category": ma.raw.category,
            "values": ma.raw.values,
            "top_matches": [
                {"management_code": m.management_code, "management_name": m.management_name,
                 "score": round(s, 2)}
                for s, m in scored[:5]
            ],
        })
    return suggestions
