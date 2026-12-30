"""Every permission and built-in role. The database stores which role each user holds."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Permission:
    area: str
    label: str


PERMISSIONS: dict[str, Permission] = {
    "data.view": Permission("Data", "See the Data Hub, its records and the corrections file"),
    "data.upload": Permission("Data", "Preview and upload files"),
    "dashboard.view": Permission("Dashboard", "See the Dashboard and its job lists"),
    "crm.view": Permission("CRM", "See their own enquiries"),
    "crm.edit": Permission("CRM", "Add, edit and move their own enquiries"),
    "org.view": Permission(
        "Organization", "See the organization profile, business units and teams"
    ),
    "org.manage": Permission(
        "Organization", "Change the organization profile, business units and teams"
    ),
    "access.view": Permission(
        "Access", "See users, roles, access requests, reviews, sign-in settings and audit history"
    ),
    "users.manage": Permission("Access", "Add and change users, and give them roles"),
    "roles.manage": Permission("Access", "Create and change custom roles"),
    "projects.manage": Permission("Access", "Create projects and choose who can open them"),
    "requests.decide": Permission("Access", "Approve or reject access requests"),
    "reviews.manage": Permission("Access", "Run access reviews"),
    "security.manage": Permission("Security", "Change session limits and the SSO draft"),
    "support.manage": Permission("Support", "Answer support requests"),
}


@dataclass(frozen=True)
class BuiltInRole:
    name: str
    description: str
    permissions: frozenset[str]


ADMINISTRATOR = "administrator"

BUILT_IN_ROLES: dict[str, BuiltInRole] = {
    ADMINISTRATOR: BuiltInRole("Administrator", "Can do everything", frozenset(PERMISSIONS)),
    "manager": BuiltInRole(
        "Manager",
        "Works with data and enquiries, and decides access requests",
        frozenset(
            {
                "data.view", "data.upload", "dashboard.view", "crm.view", "crm.edit",
                "org.view", "access.view", "requests.decide",
            }
        ),
    ),
    "analyst": BuiltInRole(
        "Analyst",
        "Works with data and the Dashboard",
        frozenset({"data.view", "data.upload", "dashboard.view", "org.view"}),
    ),
    "salesperson": BuiltInRole(
        "Salesperson",
        "Works with their own enquiries and sees the Dashboard",
        frozenset({"dashboard.view", "crm.view", "crm.edit", "org.view"}),
    ),
    "reviewer": BuiltInRole(
        "Reviewer",
        "Uses every main page, and can look at organization and access settings",
        frozenset(
            {
                "data.view", "data.upload", "dashboard.view", "crm.view", "crm.edit",
                "org.view", "access.view",
            }
        ),
    ),
}  # fmt: skip


def is_administrative(permission: str) -> bool:
    """What an account shared by several people may never hold."""
    return permission.endswith(".manage") or permission == "requests.decide"
