import traceback
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model

User = get_user_model()
u = next((x for x in User.objects.all() if hasattr(x, "organizer_profile")), None)
payload = {
    "name": "TechNova 2026 – Innovation & Technology Summit",
    "description": "Join us for TechNova 2026, an exciting technology summit bringing together developers, innovators, entrepreneurs, and technology enthusiasts. Explore the latest trends in Artificial Intelligence, Web Development, Cloud Computing, and emerging technologies. Enjoy expert sessions, live demonstrations, networking opportunities, and interactive workshops.",
    "venue_name": "blk2 233",
    "venue_city": "Jalandhar",
    "venue_address": "Lovely Professional Univerity, Jalandhar, Delhi G T Road",
    "starts_at": "2026-12-31T05:11:00.000Z",
    "ends_at": "2026-12-31T12:11:00.000Z",
}
for ip in [None, "::1", "172.18.0.1", "unknown"]:
    c = APIClient(HTTP_HOST="localhost")
    c.raise_request_exception = True
    c.force_authenticate(u)
    extra = {"HTTP_X_FORWARDED_FOR": ip} if ip else {}
    try:
        r = c.post("/api/organizer/events/create/", payload, format="json", **extra)
        print("IP", ip, "->", r.status_code)
    except Exception:
        print("IP", ip, "-> CRASH")
        traceback.print_exc()