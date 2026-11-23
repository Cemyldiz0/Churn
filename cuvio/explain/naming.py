"""FeatureNamer – kolon adlarını iş kullanıcısına okunur etikete çevirir; one-hot sütunlarını kaynağına bağlar."""
from __future__ import annotations

from ..core.helpers import TextHelper
from ..core.schema import DatasetSchema, Roles

ROLE_DISPLAY = {
    Roles.MONETARY: "Spending", Roles.FREQUENCY: "Purchase frequency", Roles.RECENCY: "Recency (days)",
    Roles.TENURE: "Customer age (days)", Roles.DATA_USAGE: "Monthly data usage", Roles.SATISFACTION: "Satisfaction score",
    Roles.COMPLAINTS: "Complaint level", Roles.CS_CALLS: "Call-center calls", Roles.CALL_CENTER: "Call-center interaction",
    Roles.PACKAGE: "Package", Roles.AGE: "Age", Roles.OCCUPATION: "Occupation", Roles.REGION: "Region",
    Roles.CUSTOMER_TYPE: "Customer type", Roles.SEGMENT: "Value segment", Roles.CLV_SCORE: "CLV score",
    Roles.CONTRACT: "Contract type", Roles.ADD_ON: "Add-on count", Roles.ROAMING: "Roaming usage",
    Roles.QUOTA_EXCEEDED: "Quota exceeded", Roles.DEVICE_HEALTH: "Device health",
}
DERIVED_DISPLAY = {
    "age_group": "Age group", "occ_x_type": "Occupation × type", "pkg_tier": "Package tier",
    "is_one_time": "One-time customer", "days_since_last": "Days since last purchase", "purchase_rate": "Purchase rate",
    "signup_month": "Signup month", "data_usage_pos": "Above-average data usage", "heavy_user": "Heavy data user",
    "usage_vs_package": "Usage vs package size", "tenure_days": "Customer age (days)",
    "spend_per_tenure": "Average spend per period", "spend_trend": "Spending trend (current vs average)", "friction_score": "Service friction score", "low_satisfaction": "Low satisfaction",
}


class FeatureNamer:
    def __init__(self, schema: DatasetSchema, categorical: list[str]) -> None:
        self.schema = schema
        self.categorical = sorted(categorical, key=len, reverse=True)

    def display(self, column: str) -> str:
        if column in self.schema.labels:
            return self.schema.labels[column]
        role = self.schema.role_of(column)
        if role and role in ROLE_DISPLAY:
            return ROLE_DISPLAY[role]
        return DERIVED_DISPLAY.get(column) or TextHelper.display_name(column)

    def owner(self, transformed_col: str) -> str:
        """one-hot sütun adı -> kaynak kolon ('package_Basic 5GB' -> 'package')."""
        for c in self.categorical:
            if transformed_col.startswith(c + "_"):
                return c
        return transformed_col

    def groups(self, transformed_cols: list[str]) -> dict[str, str]:
        return {c: self.owner(c) for c in transformed_cols}
