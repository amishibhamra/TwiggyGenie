from backend.api.addresses import router as addresses_router
from backend.api.evaluation import router as evaluation_router
from backend.api.auth import router as auth_router
from backend.api.profile import router as profile_router
from backend.api.restaurants import router as restaurants_router
from backend.api.recommendations import router as recommendations_router
from backend.api.cart import router as cart_router
from backend.api.orders import router as orders_router
from fastapi import FastAPI

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description=(
        "AI-powered food commerce backend "
        "with secure ordering and MCP integration."
    ),
    version="0.1.0"
)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(addresses_router)
app.include_router(evaluation_router)
app.include_router(restaurants_router)
app.include_router(recommendations_router)
app.include_router(cart_router)
app.include_router(orders_router)

@app.get("/")
def root():
    return {
        "name": "Twiggy Genie",
        "service": "Commerce API",
        "version": "0.1.0",
        "status": "running"
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "twiggy-commerce"
    }