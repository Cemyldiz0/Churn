from . import admin, analytics, datasets, health, insights, predict, schema

ALL = [health.router, datasets.router, schema.router, predict.router, analytics.router, admin.router, insights.router]
