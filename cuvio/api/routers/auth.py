from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from ..auth import COOKIE, Auth, is_https

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    username: str
    password: str


def _view(auth: Auth, authenticated: bool) -> dict:
    return {"required": auth.required, "authenticated": authenticated, "user": auth.user if authenticated and auth.required else None}


@router.get("/me")
def me(request: Request):
    auth: Auth = request.app.state.auth
    return _view(auth, auth.authenticated(request))


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response):
    auth: Auth = request.app.state.auth
    if not auth.required:
        return _view(auth, True)
    client = request.client.host if request.client else "-"
    if auth.locked(client):
        raise HTTPException(429, "Too many failed attempts. Try again in a few minutes.")
    if not auth.check(client, body.username.strip(), body.password):
        raise HTTPException(401, "Wrong username or password.")
    # max_age yok: tarayıcı kapanınca çerez silinir, bir sonraki açılışta yeniden giriş istenir
    response.set_cookie(COOKIE, auth.issue(), httponly=True, samesite="lax", secure=is_https(request), path="/")
    return _view(auth, True)


@router.post("/logout")
def logout(request: Request, response: Response):
    response.delete_cookie(COOKIE, path="/")
    return _view(request.app.state.auth, False)
