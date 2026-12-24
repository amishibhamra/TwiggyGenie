from fastapi import FastAPI

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description=(
        "AI-powered food commerce backend "
        "with secure ordering and MCP integration."
    ),
    version="0.1.0"
)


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