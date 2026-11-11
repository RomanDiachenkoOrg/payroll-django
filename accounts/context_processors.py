def user_role(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"user_role": ""}
    return {"user_role": user.role}
