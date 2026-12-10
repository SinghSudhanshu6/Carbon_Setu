def boiler_nav(request):
    """Boiler switcher + active-boiler flag used by base.html on every page (mirrors the reference dashboard's
    top-right boiler <select>)."""
    if not request.user.is_authenticated:
        return {}
    from .models import Boiler
    boilers = list(Boiler.objects.filter(is_active=True).select_related("company"))
    active_tag = request.session.get("active_boiler_tag") or (boilers[0].tag if boilers else None)
    active = next((b for b in boilers if b.tag == active_tag), boilers[0] if boilers else None)
    return {"nav_boilers": boilers, "active_boiler": active}
