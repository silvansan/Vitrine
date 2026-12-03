from channels.auth import AuthMiddlewareStack
from django.urls import path

from .consumers import AgentConsumer, GuestLiveConsumer

websocket_urlpatterns = [
    path("ws/agent/", AgentConsumer.as_asgi()),
    # A guest's tablet view (PIN cookie, or a staff session).
    path("ws/guest/<str:token>/", AuthMiddlewareStack(GuestLiveConsumer.as_asgi())),
]
