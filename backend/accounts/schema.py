from drf_spectacular.extensions import OpenApiAuthenticationExtension


class RevocableJWTScheme(OpenApiAuthenticationExtension):
    target_class = "accounts.authentication.RevocableJWTAuthentication"
    name = "jwtAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
