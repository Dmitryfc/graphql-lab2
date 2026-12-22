"""GraphQL-директивы проверки аутентификации и прав администратора."""

from ariadne import SchemaDirectiveVisitor
from graphql import GraphQLError, default_field_resolver


class IsAuthenticatedDirective(SchemaDirectiveVisitor):
    """Запрещает доступ к полю без валидного авторизованного пользователя."""

    def visit_field_definition(self, field, object_type):
        original_resolver = field.resolve or default_field_resolver

        def resolver(obj, info, **kwargs):
            if info.context.get("user") is None:
                raise GraphQLError("Authentication required")
            return original_resolver(obj, info, **kwargs)

        field.resolve = resolver
        return field


class IsAdminDirective(SchemaDirectiveVisitor):
    """Разрешает доступ к полю только пользователям с флагом is_admin=True."""

    def visit_field_definition(self, field, object_type):
        original_resolver = field.resolve or default_field_resolver

        def resolver(obj, info, **kwargs):
            user = info.context.get("user")
            if user is None:
                raise GraphQLError("Authentication required")
            if not user.is_admin:
                raise GraphQLError("Admin only")
            return original_resolver(obj, info, **kwargs)

        field.resolve = resolver
        return field