from . import admin, analytics, auth, datasets, health, insights, predict, schema

ALL = [health.router, auth.router, datasets.router, schema.router, predict.router, analytics.router, admin.router, insights.router]
