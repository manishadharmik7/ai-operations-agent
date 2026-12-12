from fastapi import Depends , HTTPException
from fastapi.security import HTTPBearer , HTTPAuthorizationCredentials

DEMO_TOKENS = {
    "token-e101": "E101",
    "token-e102": "E102",
    "token-e103": "E103",
}

bearer = HTTPBearer()   # reads the "Authorization: Bearer <token>" header

def get_current_employee(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> str:
    """Return the logged-in employee ID, or stop the request with 401."""
    token = creds.credentials
    employee_id = DEMO_TOKENS.get(token)
    if employee_id is None:
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    return employee_id
