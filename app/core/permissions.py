"""
Role and Dashboard URL Mapping
Simple role-based configuration without database tables
"""

# Valid role values
VALID_ROLES = [
    'super_admin',
    'factory_manager',
    'stock_manager',
    'transport_manager',
    'office_admin',
    'telecaller',
    'salesman',
    'dealer',
    'accounts_manager'
]

# Role to Dashboard URL mapping
ROLE_DASHBOARDS = {
    'super_admin': '/admin',
    'factory_manager': '/factory',
    'stock_manager': '/stock',
    'transport_manager': '/transport',
    'office_admin': '/office',
    'telecaller': '/telecaller',
    'salesman': '/sales',
    'dealer': '/dealer',
    'accounts_manager': '/reports',
}

# Role display names
ROLE_DISPLAY_NAMES = {
    'super_admin': 'Super Admin',
    'factory_manager': 'Factory Manager',
    'stock_manager': 'Stock Manager',
    'transport_manager': 'Transport Manager',
    'office_admin': 'Office Admin',
    'telecaller': 'Telecaller',
    'salesman': 'Salesman',
    'dealer': 'Dealer/Distributor',
    'accounts_manager': 'Accounts Manager',
}

def get_dashboard_url(role: str) -> str:
    """
    Get dashboard URL for a given role
    
    Args:
        role: Role name (e.g., 'super_admin')
        
    Returns:
        Dashboard URL path
    """
    return ROLE_DASHBOARDS.get(role, '/dashboard')

def get_role_display_name(role: str) -> str:
    """
    Get display name for a role
    
    Args:
        role: Role name (e.g., 'super_admin')
        
    Returns:
        Display name (e.g., 'Super Admin')
    """
    return ROLE_DISPLAY_NAMES.get(role, role.replace('_', ' ').title())

def is_valid_role(role: str) -> bool:
    """
    Check if a role is valid
    
    Args:
        role: Role name to validate
        
    Returns:
        True if role is valid
    """
    return role in VALID_ROLES

def get_all_roles() -> list:
    """
    Get all available roles with their details
    
    Returns:
        List of role dictionaries
    """
    return [
        {
            'name': role,
            'display_name': ROLE_DISPLAY_NAMES[role],
            'dashboard_url': ROLE_DASHBOARDS[role]
        }
        for role in VALID_ROLES
    ]
