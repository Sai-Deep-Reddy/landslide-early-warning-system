"""Shared policy for routes disabled pending authenticated access."""

from fastapi import HTTPException, status

LOCKED_REASON_CODE = "ACCESS_CONTROL_NOT_CONFIGURED"

LOCKED_API_ROUTES = {
    ("/api/v1/feedback", "GET"): LOCKED_REASON_CODE,
    ("/api/v1/alerts", "GET"): LOCKED_REASON_CODE,
    ("/api/v1/alerts/{alert_id}", "GET"): LOCKED_REASON_CODE,
    ("/api/v1/alerts", "POST"): LOCKED_REASON_CODE,
    ("/api/v1/ingestion/trigger", "POST"): LOCKED_REASON_CODE,
    ("/api/community-reports", "GET"): LOCKED_REASON_CODE,
    ("/api/community-reports", "POST"): LOCKED_REASON_CODE,
    ("/api/subscribers", "GET"): LOCKED_REASON_CODE,
    ("/api/subscribers", "POST"): LOCKED_REASON_CODE,
    ("/api/subscribers", "DELETE"): LOCKED_REASON_CODE,
    ("/api/subscribers/test-sms", "POST"): LOCKED_REASON_CODE,
    ("/api/alerts", "GET"): LOCKED_REASON_CODE,
}


def locked_access_exception(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"reason_code": LOCKED_REASON_CODE, "message": message},
    )


def locked_route_openapi_extra() -> dict:
    return {
        "x-terrasentinel-access": "locked",
        "x-terrasentinel-reason-code": LOCKED_REASON_CODE,
    }


def locked_route_responses() -> dict:
    return {
        403: {
            "description": "Disabled until authenticated access is implemented.",
            "content": {
                "application/json": {
                    "example": {
                        "success": False,
                        "error": {
                            "code": "HTTP_403",
                            "reason_code": LOCKED_REASON_CODE,
                            "message": {
                                "reason_code": LOCKED_REASON_CODE,
                                "message": "This endpoint is disabled until authenticated access is implemented.",
                            },
                            "path": "/api/locked-route",
                        },
                    }
                }
            },
        }
    }
