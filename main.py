from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import spending, risk, forecast, advisor, users

app = FastAPI(
    title="Financial AI Backend",
    description="Spending analysis, risk scoring, forecasting & AI advisor",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router,    prefix="/api/users",    tags=["Users"])
app.include_router(spending.router, prefix="/api/spending", tags=["Spending Analysis"])
app.include_router(risk.router,      prefix="/api/risk",      tags=["Risk Assessment"])
app.include_router(forecast.router,  prefix="/api/forecast",  tags=["Forecasting"])
app.include_router(advisor.router,   prefix="/api/advisor",   tags=["AI Advisor"])

@app.get("/")
def root():
    return {"message": "Financial AI Backend is running 🚀"}

@app.get("/health")
def health():
    return {"status": "ok"}