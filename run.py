"""Start the local API with a concise error when setup is incomplete."""


def main() -> None:
    try:
        import uvicorn
        from src.api import app
    except ModuleNotFoundError as exc:
        if exc.name in {"fastapi", "uvicorn"}:
            raise SystemExit(
                "Missing API dependency. Run 'python -m pip install -r requirements.txt' first."
            ) from None
        raise SystemExit(f"Application startup failed because module '{exc.name}' is unavailable.") from None
    except Exception as exc:
        raise SystemExit(f"Application startup failed: {exc}") from None

    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
