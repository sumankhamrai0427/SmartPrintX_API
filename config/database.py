from config.extensions import db


def seed_reference_data():
    """Ensure core system roles, permissions, and default plan exist (idempotent)."""
    from models.role import Role
    from models.permission import Permission
    from models.role_permission import RolePermission
    from models.subscription_plan import SubscriptionPlan

    roles_data = [
        ('super_admin', 'Super Admin'),
        ('store_owner', 'Store Owner'),
        ('store_manager', 'Store Manager'),
        ('print_operator', 'Print Operator'),
        ('cashier', 'Cashier'),
        ('customer', 'Customer'),
    ]
    role_map = {}
    for code, name in roles_data:
        role = Role.query.filter_by(code=code).first()
        if not role:
            role = Role(code=code, name=name, is_system=True)
            db.session.add(role)
        role_map[code] = role

    perms_data = [
        ('store.manage', 'store', 'Manage store profile and settings'),
        ('staff.manage', 'staff', 'Invite and manage store staff and permissions'),
        ('qr.view', 'qr', 'View store QR codes and scan stats'),
        ('qr.manage', 'qr', 'Generate and toggle store QR codes'),
        ('printers.view', 'printers', 'View printers and agent status'),
        ('printers.manage', 'printers', 'Register and configure printers and agents'),
        ('pricing.manage', 'pricing', 'Manage paper types and pricing rules'),
        ('orders.view', 'orders', 'View customer orders'),
        ('orders.manage', 'orders', 'Approve, mark ready, mark delivered'),
        ('orders.refund', 'orders', 'Issue order refunds'),
        ('payments.cash', 'payments', 'Confirm manual cash payments'),
        ('jobs.view', 'jobs', 'View print job queue'),
        ('jobs.manage', 'jobs', 'Assign printer, retry, or cancel print jobs'),
        ('jobs.reprint', 'jobs', 'Authorize reprints for completed jobs'),
        ('reports.view', 'reports', 'View store analytics and reports'),
        ('audit.view', 'audit', 'View store audit logs'),
    ]
    perm_map = {}
    for code, module, desc in perms_data:
        perm = Permission.query.filter_by(code=code).first()
        if not perm:
            perm = Permission(code=code, module=module, description=desc)
            db.session.add(perm)
        perm_map[code] = perm

    db.session.flush()

    role_perm_matrix = {
        'store_owner': list(perm_map.keys()),
        'store_manager': [c for c in perm_map if c not in ('staff.manage', 'orders.refund')],
        'print_operator': ['printers.view', 'orders.view', 'orders.manage', 'jobs.view', 'jobs.manage'],
        'cashier': ['orders.view', 'orders.manage', 'payments.cash'],
    }
    for role_code, perm_codes in role_perm_matrix.items():
        role = role_map[role_code]
        for p_code in perm_codes:
            perm = perm_map[p_code]
            exists = RolePermission.query.filter_by(role_id=role.id, permission_id=perm.id).first()
            if not exists:
                db.session.add(RolePermission(role_id=role.id, permission_id=perm.id))

    if not SubscriptionPlan.query.filter_by(code='starter').first():
        db.session.add(
            SubscriptionPlan(
                code='starter',
                name='Starter',
                monthly_price=0,
                max_printers=2,
                max_agents=1,
                max_storage_mb=1024,
                max_monthly_jobs=500,
                is_active=True,
            )
        )

    db.session.commit()
