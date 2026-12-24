"""Modern OAuth client setup for official MCP Python SDK v2."""
from mcp.client.oauth import BrowserAuth, RegisteredClient, ServerSettings

def make_oauth_auth(server_url: str, client_id: str = '', client_secret: str = '', issuer: str | None = None):
    server_settings = None
    if client_id:
        if not issuer:
            raise ValueError('Pre-registered OAuth client requires the authorization-server issuer from published metadata.')
        # Register this URI with Vita Dream. SDK substitutes issuer_hash using discovered issuer.
        settings = ServerSettings(
            client=RegisteredClient(issuer=issuer, client_id=client_id, client_secret=client_secret or None),
            redirect_uri='http://127.0.0.1:3030/{issuer_hash}/callback',
        )
        server_settings = {server_url: settings}
    return BrowserAuth('Vita Dream Python MCP Connectivity Test', server_settings=server_settings)
