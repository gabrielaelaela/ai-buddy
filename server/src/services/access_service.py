
"""Business logic for mock corporate access requests."""

from src.repositories.access_repository import (
    create_request,
    get_request,
    get_user_requests,
)


AVAILABLE_SERVICES = {
    "confluence",
    "jira",
}


class UnsupportedServiceError(Exception):
    pass


class AccessRequestNotFoundError(Exception):
    pass



async def request_access(
    user_id: int,
    service: str,
) -> dict:
    if user_id <= 0:
        raise ValueError("Invalid user ID")

    service = service.strip().lower()

    if service not in AVAILABLE_SERVICES:
        raise UnsupportedServiceError(
            f"Service '{service}' is not supported"
        )

    request, created = await create_request(
        user_id=user_id,
        service=service,
    )

    return {
        "request": request,
        "created": created,
    }



async def get_access_request_status(
    user_id: int,
    request_id: str,
) -> dict:
    request = await get_request(
        request_id=request_id,
        user_id=user_id,
    )

    if request is None:
        raise AccessRequestNotFoundError(
            "Access request not found"
        )

    return request


async def get_my_access_requests(
    user_id: int,
) -> list[dict]:
    if user_id <= 0:
        raise ValueError("Invalid user ID")

    return await get_user_requests(user_id)
