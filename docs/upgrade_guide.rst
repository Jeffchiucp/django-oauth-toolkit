Upgrade Guide
=============

This guide helps you upgrade django-oauth-toolkit from version 1.5.0 to 3.1.0.

.. contents:: Table of Contents
   :local:
   :depth: 2

Overview
--------

Upgrading from django-oauth-toolkit 1.5.0 to 3.1.0 involves crossing **two major version changes** (1.x → 2.x → 3.x).
This guide covers all breaking changes, migration requirements, and upgrade strategies.

.. warning::
   Version 2.0.0 introduced **critical breaking changes** that require careful planning:

   * Client secrets are automatically hashed (cannot be reversed)
   * PKCE is required by default
   * OOB redirect URIs are removed
   * OIDC claim scope behavior changed

Version Compatibility Matrix
-----------------------------

.. list-table::
   :header-rows: 1
   :widths: 20 20 20 40

   * - DOT Version
     - Django Version
     - Python Version
     - Key Changes
   * - 1.5.0
     - 2.2 - 3.1
     - 2.7, 3.5 - 3.9
     - OIDC support added
   * - 2.0.0
     - 2.2 - 4.0
     - 3.6 - 3.10
     - **BREAKING**: PKCE required, client secret hashing, OOB removed
   * - 3.0.0
     - 4.2 - 5.0
     - 3.8 - 3.12
     - **BREAKING**: Token checksum, Django 4.2+ required
   * - 3.1.0
     - 4.2 - 5.2
     - 3.8 - 3.14
     - Wildcard URIs, organization move

Database Migrations
-------------------

Total Migrations Required
~~~~~~~~~~~~~~~~~~~~~~~~~

When upgrading from 1.5.0 to 3.1.0, **13 migrations** will run:

.. list-table::
   :header-rows: 1
   :widths: 10 50 40

   * - Number
     - Migration
     - Description
   * - 0002
     - ``0002_auto_20190406_1805``
     - Adds PKCE support fields (``code_challenge``, ``code_challenge_method``)
   * - 0003
     - ``0003_auto_20201211_1314``
     - Changes ``Grant.redirect_uri`` to TextField
   * - 0004
     - ``0004_auto_20200902_2022``
     - Adds OIDC support (algorithm, IDToken model, nonce, claims)
   * - 0005
     - ``0005_auto_20211222_2352``
     - Fixes ``related_name`` relationships
   * - 0006
     - ``0006_alter_application_client_secret``
     - ⚠️ **CRITICAL**: Hashes all client secrets
   * - 0007
     - ``0007_application_post_logout_redirect_uris``
     - Adds OIDC logout support
   * - 0008
     - ``0008_alter_accesstoken_token``
     - Changes token field to CharField with db_index
   * - 0009
     - ``0009_add_hash_client_secret``
     - Adds ``hash_client_secret`` boolean field
   * - 0010
     - ``0010_application_allowed_origins``
     - Adds CORS origins support
   * - 0011
     - ``0011_refreshtoken_token_family``
     - Adds token family for refresh token reuse protection
   * - 0012
     - ``0012_add_token_checksum``
     - ⚠️ **BREAKING**: Adds token checksum, changes token to TextField
   * - 0013
     - ``0013_alter_application_authorization_grant_type_device``
     - Adds device authorization grant

Critical Migrations
~~~~~~~~~~~~~~~~~~~

Migration 0006: Client Secret Hashing
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**File:** ``oauth2_provider/migrations/0006_alter_application_client_secret.py``

This migration automatically hashes ALL existing ``client_secret`` values using Django's password hashing.

**Impact:**

* Once migrated, **original cleartext secrets are permanently lost**
* All OAuth clients must update to use the new hashed secrets
* Rollback **cannot restore** cleartext secrets

**Required Action BEFORE Migration:**

.. code-block:: python

   # Export all client secrets to a secure file
   python manage.py shell

   >>> from oauth2_provider.models import Application
   >>> import csv
   >>> with open('client_secrets_backup.csv', 'w') as f:
   ...     writer = csv.writer(f)
   ...     writer.writerow(['Name', 'Client ID', 'Client Secret'])
   ...     for app in Application.objects.all():
   ...         writer.writerow([app.name, app.client_id, app.client_secret])

Migration 0012: Token Checksum
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**File:** ``oauth2_provider/migrations/0012_add_token_checksum.py``

This migration changes ``AccessToken.token`` from CharField(255) to TextField and adds a SHA-256 checksum field.

**Impact:**

* Enables JWT tokens with additional claims (>255 characters)
* Large database migration if you have many tokens (uses iterator for batching)
* Adds new indexed ``token_checksum`` field

**Performance Note:** This migration touches every access token. For databases with millions of tokens, consider maintenance windows.

Breaking Changes
----------------

1. Client Secret Hashing (Version 2.0.0)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Severity:** CRITICAL

**What Changed:**

All ``Application.client_secret`` values are hashed using Django's default password hasher (PBKDF2 by default).

**Impact:**

* Secrets cannot be retrieved after migration
* Clients must use the cleartext secret exported before migration
* Using the hashed value will result in ``{"error": "invalid_client"}``

**Migration Path:**

1. **Before upgrading:** Export all secrets (see Migration 0006 above)
2. **After upgrading:** Distribute exported secrets to all OAuth clients
3. **For new applications:** Copy secret from Django admin before saving

**Disabling Hashing (Not Recommended):**

If you need to disable hashing for specific applications (e.g., using HS256 JWT signatures):

.. code-block:: python

   # When creating an application
   app = Application.objects.create(
       name="My App",
       hash_client_secret=False,  # Store cleartext
       ...
   )

.. warning::
   Only disable hashing if absolutely necessary (e.g., HS256 JWT validation). This stores secrets in cleartext.

2. PKCE Required by Default (Version 2.0.0)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Severity:** CRITICAL

**What Changed:**

``PKCE_REQUIRED`` setting default changed from ``False`` to ``True``.

**Impact:**

* OAuth clients without PKCE support will fail with ``{"error": "invalid_client"}``
* Authorization code flow requires ``code_challenge`` and ``code_verifier``

**Reference:** `OAuth 2.0 Security Best Current Practice <https://datatracker.ietf.org/doc/html/draft-ietf-oauth-security-topics#section-2.1>`_

**Migration Path:**

**Option A: Update clients to support PKCE (Recommended)**

.. code-block:: javascript

   // Generate code verifier and challenge
   const codeVerifier = generateRandomString(128);
   const codeChallenge = base64UrlEncode(sha256(codeVerifier));

   // Authorization request
   const authUrl = `/o/authorize/?` +
     `response_type=code&` +
     `client_id=${clientId}&` +
     `redirect_uri=${redirectUri}&` +
     `code_challenge=${codeChallenge}&` +
     `code_challenge_method=S256`;

   // Token request
   fetch('/o/token/', {
     method: 'POST',
     body: new URLSearchParams({
       grant_type: 'authorization_code',
       code: authCode,
       redirect_uri: redirectUri,
       client_id: clientId,
       code_verifier: codeVerifier
     })
   });

**Option B: Disable PKCE requirement (Temporary)**

.. code-block:: python

   # settings.py
   OAUTH2_PROVIDER = {
       'PKCE_REQUIRED': False,  # Only during migration period
   }

**Option C: Per-client PKCE requirement**

.. code-block:: python

   # settings.py
   def pkce_required(client_id):
       # Require PKCE only for public clients
       app = Application.objects.get(client_id=client_id)
       return app.client_type == Application.CLIENT_PUBLIC

   OAUTH2_PROVIDER = {
       'PKCE_REQUIRED': pkce_required,
   }

3. OOB Flow Removed (Version 2.0.0)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Severity:** CRITICAL (for affected apps)

**What Changed:**

Support for ``urn:ietf:wg:oauth:2.0:oob`` and ``urn:ietf:wg:oauth:2.0:oob:auto`` redirect URIs was removed.

**Reason:** Security concerns. Google deprecated OOB on 2022-10-03.

**Impact:**

* Mobile/desktop apps using OOB redirect URIs will **completely fail**
* Authorization requests will be rejected

**Migration Path:**

Replace OOB URIs with `RFC 8252 <https://datatracker.ietf.org/doc/html/rfc8252>`_ loopback addresses:

.. code-block:: python

   # OLD (no longer works)
   redirect_uri = "urn:ietf:wg:oauth:2.0:oob"

   # NEW (RFC 8252 compliant)
   redirect_uri = "http://127.0.0.1:8080/callback"  # IPv4
   redirect_uri = "http://[::1]:8080/callback"      # IPv6

**Finding OOB URIs in Database:**

.. code-block:: python

   from oauth2_provider.models import Application

   # Find applications using OOB
   oob_apps = Application.objects.filter(
       redirect_uris__contains='urn:ietf:wg:oauth:2.0:oob'
   )

   for app in oob_apps:
       print(f"App '{app.name}' uses OOB: {app.redirect_uris}")

4. OIDC Claim Scope Behavior (Version 2.0.0)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Severity:** MODERATE

**What Changed:**

Default OIDC claim scopes now control which claims are returned in ID tokens and UserInfo responses.

**Impact:**

* OIDC responses may return different claims than before
* Standard scopes (``profile``, ``email``, ``address``, ``phone``) now map to specific claims

**Migration Path:**

**Option A: Accept new behavior (Recommended)**

The new behavior aligns with OpenID Connect Core specification.

**Option B: Restore pre-2.x behavior**

.. code-block:: python

   # your_app/oauth_validators.py
   from oauth2_provider.oauth2_validators import OAuth2Validator

   class CustomValidator(OAuth2Validator):
       oidc_claim_scope = None  # Disable claim scope filtering

   # settings.py
   OAUTH2_PROVIDER = {
       'OAUTH2_VALIDATOR_CLASS': 'your_app.oauth_validators.CustomValidator',
   }

5. Token TextField Change (Version 3.0.0)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Severity:** MODERATE (performance impact)

**What Changed:**

* ``AccessToken.token`` changed from ``CharField(max_length=255)`` to ``TextField``
* Added ``token_checksum`` field for validation (SHA-256)

**Impact:**

* Enables JWT tokens with additional claims (>255 characters)
* Large database migration for existing tokens
* Queries now use checksum field instead of token field for lookups

**No Action Required:** Migration handles everything automatically.

6. Django Version Requirements (Version 3.0.0)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Severity:** CRITICAL

**What Changed:**

* **Old minimum:** Django 1.11, Python 2.7
* **New minimum:** Django 4.2, Python 3.8

**Impact:**

* Cannot upgrade django-oauth-toolkit without upgrading Django first
* Must upgrade Python if using version < 3.8

**Migration Path:**

1. Upgrade Django to 4.2+ first
2. Upgrade Python to 3.8+ if needed
3. Then upgrade django-oauth-toolkit

Settings Changes
----------------

New Settings in 2.0.0+
~~~~~~~~~~~~~~~~~~~~~~

PKCE_REQUIRED
^^^^^^^^^^^^^

**Default:** ``True`` (changed from ``False``)

**Type:** ``bool`` or ``callable``

Whether PKCE is required for authorization code grants.

.. code-block:: python

   OAUTH2_PROVIDER = {
       # Boolean
       'PKCE_REQUIRED': True,

       # Or callable taking client_id
       'PKCE_REQUIRED': lambda client_id: True,
   }

New Settings in 3.0.0+
~~~~~~~~~~~~~~~~~~~~~~

REFRESH_TOKEN_REUSE_PROTECTION
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Default:** ``False``

**Recommended:** ``True``

When enabled with ``ROTATE_REFRESH_TOKEN``, detects refresh token reuse and revokes all related tokens.

.. code-block:: python

   OAUTH2_PROVIDER = {
       'REFRESH_TOKEN_REUSE_PROTECTION': True,  # Recommended for security
       'ROTATE_REFRESH_TOKEN': True,
   }

**Security Benefit:** Protects against token theft. See `OAuth 2.0 Security Best Current Practice <https://datatracker.ietf.org/doc/html/draft-ietf-oauth-security-topics-29#name-recommendations>`_.

New Settings in 3.1.0+
~~~~~~~~~~~~~~~~~~~~~~

ALLOW_URI_WILDCARDS
^^^^^^^^^^^^^^^^^^^

**Default:** ``False``

**Use Case:** CI/CD branch deployments (Vercel, Netlify, Cloudflare Pages)

.. warning::
   Enabling this setting can introduce security vulnerabilities. Only enable if you understand the risks.

.. code-block:: python

   OAUTH2_PROVIDER = {
       'ALLOW_URI_WILDCARDS': True,
   }

**Example Usage:**

.. code-block:: python

   # Application redirect_uris
   redirect_uris = """
   https://*.preview.example.com/callback
   https://*-staging.example.com/callback
   """

**Restrictions:**

* Only ``*`` wildcard character allowed
* Must be prefix to domain (first character)
* Cannot be in top or second-level domain
* ``https://*.example.com`` ✓ Allowed
* ``https://*.com`` ✗ Not allowed

Removed Settings/APIs
~~~~~~~~~~~~~~~~~~~~~~

Version 3.0.0 removed deprecated items from 2.4.0:

* ``RedirectURIValidator`` → Use ``AllowedURIValidator``
* ``WildcardSet`` → Removed
* ``validate_logout_request`` → Removed

Upgrade Instructions
--------------------

Pre-Upgrade Checklist
~~~~~~~~~~~~~~~~~~~~~

Before starting the upgrade:

.. code-block:: bash

   # 1. Backup your database
   python manage.py dumpdata oauth2_provider > oauth_backup_$(date +%Y%m%d).json

   # 2. Export all client secrets (CRITICAL!)
   python manage.py shell -c "
   from oauth2_provider.models import Application
   import csv
   with open('client_secrets_backup.csv', 'w') as f:
       writer = csv.writer(f)
       writer.writerow(['Name', 'Client ID', 'Client Secret', 'Redirect URIs'])
       for app in Application.objects.all():
           writer.writerow([app.name, app.client_id, app.client_secret, app.redirect_uris])
   "

   # 3. Find applications using OOB
   python manage.py shell -c "
   from oauth2_provider.models import Application
   oob_apps = Application.objects.filter(redirect_uris__contains='urn:ietf:wg:oauth:2.0:oob')
   for app in oob_apps:
       print(f'WARNING: {app.name} uses OOB redirect URI')
   "

   # 4. Document Python/Django versions
   python --version
   python manage.py --version

Upgrade Strategies
~~~~~~~~~~~~~~~~~~

Strategy 1: Staged Upgrade (Recommended)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Upgrade through intermediate versions with testing at each stage.

.. code-block:: bash

   # Stage 1: Upgrade to 2.0.0
   pip install 'django-oauth-toolkit>=2.0.0,<2.1.0'
   python manage.py migrate oauth2_provider

   # Update settings.py for 2.0.0
   # OAUTH2_PROVIDER = {'PKCE_REQUIRED': False}  # Temporarily

   # Test all OAuth flows
   python manage.py test

   # Manual testing checklist:
   # - Authorization code flow
   # - Client credentials flow
   # - Refresh token flow
   # - Token introspection

   # Stage 2: Upgrade to 3.0.0
   # (Ensure Django 4.2+ first!)
   pip install django>=4.2
   pip install 'django-oauth-toolkit>=3.0.0,<3.1.0'
   python manage.py migrate oauth2_provider

   # Test again

   # Stage 3: Upgrade to 3.1.0
   pip install 'django-oauth-toolkit>=3.1.0,<4.0.0'
   python manage.py migrate oauth2_provider

   # Final testing

Strategy 2: Direct Upgrade (Advanced)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

For experienced users with comprehensive test coverage.

.. code-block:: bash

   # Ensure Django 4.2+ first
   pip install django>=4.2

   # Direct upgrade
   pip install 'django-oauth-toolkit>=3.1.0,<4.0.0'

   # Run all migrations
   python manage.py migrate oauth2_provider

   # Comprehensive testing required

Post-Upgrade Steps
~~~~~~~~~~~~~~~~~~

1. Update Settings
^^^^^^^^^^^^^^^^^^

.. code-block:: python

   # settings.py
   OAUTH2_PROVIDER = {
       # Security settings (recommended)
       'PKCE_REQUIRED': True,  # After clients updated
       'REFRESH_TOKEN_REUSE_PROTECTION': True,
       'ROTATE_REFRESH_TOKEN': True,

       # Optional: Customize token expiration
       'ACCESS_TOKEN_EXPIRE_SECONDS': 36000,  # 10 hours
       'REFRESH_TOKEN_EXPIRE_SECONDS': 86400 * 30,  # 30 days

       # Optional: For OIDC users
       'OIDC_ENABLED': False,  # Set to True if using OIDC
   }

2. Distribute New Client Secrets
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Send the exported client secrets to all OAuth client application owners.

.. code-block:: text

   Subject: ACTION REQUIRED: OAuth Client Secret Update

   The OAuth authorization server has been upgraded. Your application's
   client secret has changed.

   New credentials:
   - Client ID: abc123 (unchanged)
   - Client Secret: [new_secret_from_backup]

   Update your application configuration immediately.

3. Update Client Applications
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**For PKCE:**

If ``PKCE_REQUIRED=True``, update all authorization code flow clients:

.. code-block:: python

   # Example Python client using requests-oauthlib
   from requests_oauthlib import OAuth2Session

   # Create session with PKCE
   client = OAuth2Session(
       client_id,
       redirect_uri=redirect_uri,
       code_verifier=generate_code_verifier()
   )

   # Authorization URL automatically includes code_challenge
   authorization_url, state = client.authorization_url(
       'https://oauth.example.com/o/authorize/'
   )

**For OOB Replacement:**

Update native apps to use loopback addresses:

.. code-block:: python

   # OLD
   redirect_uri = "urn:ietf:wg:oauth:2.0:oob"

   # NEW - Start local server on random port
   import http.server
   import socketserver
   from urllib.parse import urlparse, parse_qs

   # Find available port
   with socketserver.TCPServer(('127.0.0.1', 0), None) as s:
       port = s.server_address[1]

   redirect_uri = f"http://127.0.0.1:{port}/callback"

4. Testing Checklist
^^^^^^^^^^^^^^^^^^^^

.. code-block:: text

   □ Authorization Code Flow
     □ With PKCE (if enabled)
     □ Without PKCE (if disabled)
     □ State parameter preserved

   □ Implicit Flow (if used)
     □ Access token returned
     □ Token validation works

   □ Client Credentials Flow
     □ Confidential clients authenticate
     □ Access token issued

   □ Resource Owner Password Flow (if used)
     □ User credentials authenticate
     □ Access token issued

   □ Refresh Token Flow
     □ Refresh token rotation (if enabled)
     □ Reuse protection (if enabled)
     □ Token family tracking

   □ Token Introspection
     □ Valid tokens return active: true
     □ Invalid tokens return active: false
     □ Expired tokens handled correctly

   □ OIDC Flows (if enabled)
     □ ID token issued
     □ UserInfo endpoint returns claims
     □ Claims match requested scopes
     □ Logout flow works (if enabled)

   □ Edge Cases
     □ Long JWT tokens (>255 chars) work
     □ No OOB redirect URIs remain
     □ All client secrets work
     □ Error messages appropriate

Troubleshooting
---------------

Common Issues
~~~~~~~~~~~~~

Error: ``{"error": "invalid_client"}``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Causes:**

1. Using hashed client secret instead of cleartext
2. PKCE required but not provided
3. Client credentials incorrect

**Solutions:**

.. code-block:: python

   # 1. Check if using correct secret (from backup)
   # 2. Check PKCE_REQUIRED setting
   OAUTH2_PROVIDER = {'PKCE_REQUIRED': False}  # Temporarily

   # 3. Verify client credentials
   from oauth2_provider.models import Application
   app = Application.objects.get(client_id='your_client_id')
   print(f"Hash enabled: {app.hash_client_secret}")

   # Test authentication
   app.check_client_secret('your_secret')  # Should return True

Error: Migration fails on 0006 or 0012
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Symptom:** Large database causes migration timeout

**Solution:**

.. code-block:: python

   # For migration 0012 specifically
   # The migration already uses iterator() for batching
   # But you may need to increase database timeout

   # settings.py
   DATABASES = {
       'default': {
           ...
           'OPTIONS': {
               'connect_timeout': 600,  # 10 minutes
           }
       }
   }

Error: OIDC claims missing
^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Symptom:** UserInfo endpoint returns fewer claims after upgrade

**Cause:** New claim scope filtering in 2.0.0+

**Solution:**

.. code-block:: python

   # Option 1: Request correct scopes
   scope = "openid profile email"  # Include standard scopes

   # Option 2: Disable claim scope filtering
   # your_app/validators.py
   from oauth2_provider.oauth2_validators import OAuth2Validator

   class CustomValidator(OAuth2Validator):
       oidc_claim_scope = None

   # settings.py
   OAUTH2_PROVIDER = {
       'OAUTH2_VALIDATOR_CLASS': 'your_app.validators.CustomValidator',
   }

Error: OOB redirect URI rejected
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Symptom:** ``redirect_uri`` validation fails with OOB URIs

**Cause:** OOB support removed in 2.0.0

**Solution:**

.. code-block:: python

   # Update application redirect URIs
   from oauth2_provider.models import Application

   app = Application.objects.get(name='My Native App')

   # Remove OOB
   app.redirect_uris = app.redirect_uris.replace(
       'urn:ietf:wg:oauth:2.0:oob',
       'http://127.0.0.1:8080/callback'
   )
   app.save()

Rollback Procedures
~~~~~~~~~~~~~~~~~~~

If you need to rollback:

.. warning::
   Migration 0006 (client secret hashing) **cannot be fully reversed**.
   Hashed secrets will remain hashed.

.. code-block:: bash

   # 1. Rollback migrations
   python manage.py migrate oauth2_provider 0001_initial

   # 2. Downgrade package
   pip install 'django-oauth-toolkit==1.5.0'

   # 3. Restore database backup
   # Be VERY careful - this will lose any new data
   python manage.py loaddata oauth_backup_YYYYMMDD.json

**Better Alternative:** Fix issues without rollback

.. code-block:: python

   # For PKCE issues
   OAUTH2_PROVIDER = {'PKCE_REQUIRED': False}

   # For client secret issues
   # Regenerate secrets for affected applications
   from oauth2_provider.models import Application
   app = Application.objects.get(name='My App')
   app.client_secret = 'new-secret-123'  # Will be hashed on save
   app.save()
   # Copy 'new-secret-123' before it's lost!

Getting Help
~~~~~~~~~~~~

If you encounter issues:

1. **Check the CHANGELOG:** :doc:`changelog` for version-specific notes
2. **Search GitHub Issues:** `django-oauth-toolkit issues <https://github.com/django-oauth/django-oauth-toolkit/issues>`_
3. **Ask Questions:** `Submit a question <https://github.com/django-oauth/django-oauth-toolkit/issues/new?assignees=&labels=question&template=question.md&title=>`_
4. **Review Documentation:** :doc:`index`

Additional Resources
--------------------

* :doc:`settings` - Complete settings reference
* :doc:`oidc` - OpenID Connect configuration
* :doc:`changelog` - Detailed version history
* :doc:`management_commands` - Management command reference
* `OAuth 2.0 Security Best Current Practice <https://datatracker.ietf.org/doc/html/draft-ietf-oauth-security-topics>`_
* `RFC 7636 - PKCE <https://datatracker.ietf.org/doc/html/rfc7636>`_
* `RFC 8252 - OAuth for Native Apps <https://datatracker.ietf.org/doc/html/rfc8252>`_

Version-Specific Notes
----------------------

1.5.0 → 2.0.0
~~~~~~~~~~~~~

**Most Critical Upgrade**

This is the most significant breaking change in the upgrade path.

**Key Changes:**

* Client secret hashing (irreversible)
* PKCE required by default
* OOB URIs removed
* OIDC claim scopes

**Time Required:** Plan for 1-2 weeks including:

* Pre-migration preparation (1-2 days)
* Migration and testing (2-3 days)
* Client application updates (3-5 days)
* User support and bug fixes (3-5 days)

2.0.0 → 3.0.0
~~~~~~~~~~~~~

**Moderate Impact**

**Key Changes:**

* Django 4.2+ required (biggest blocker)
* Token checksum for long tokens
* Removed deprecated APIs

**Time Required:** 3-5 days including Django upgrade

3.0.0 → 3.1.0
~~~~~~~~~~~~~

**Low Impact**

**Key Changes:**

* Organization move (no code changes)
* Wildcard URI support (optional feature)
* Device authorization grant (optional feature)

**Time Required:** 1-2 days for testing

Quick Reference
---------------

Critical Actions Summary
~~~~~~~~~~~~~~~~~~~~~~~~

Before Migration
^^^^^^^^^^^^^^^^

.. code-block:: bash

   # 1. Backup database
   pg_dump mydb > backup.sql  # PostgreSQL
   # OR
   mysqldump mydb > backup.sql  # MySQL

   # 2. Export secrets
   python manage.py shell -c "
   from oauth2_provider.models import Application
   for app in Application.objects.all():
       print(f'{app.client_id}:{app.client_secret}')
   " > secrets_backup.txt

   # 3. Check Django version
   python -c "import django; print(django.get_version())"

After Migration
^^^^^^^^^^^^^^^

.. code-block:: python

   # settings.py - Essential settings
   OAUTH2_PROVIDER = {
       'PKCE_REQUIRED': False,  # Change to True when ready
       'REFRESH_TOKEN_REUSE_PROTECTION': True,
   }

Setting Defaults Reference
~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 20 20 20

   * - Setting
     - 1.5.0 Default
     - 3.1.0 Default
     - Action
   * - ``PKCE_REQUIRED``
     - ``False``
     - ``True``
     - Review clients
   * - ``REFRESH_TOKEN_REUSE_PROTECTION``
     - N/A
     - ``False``
     - Consider enabling
   * - ``ROTATE_REFRESH_TOKEN``
     - ``True``
     - ``True``
     - No change
   * - ``ALLOW_URI_WILDCARDS``
     - N/A
     - ``False``
     - No change
   * - ``OIDC_ENABLED``
     - ``False``
     - ``False``
     - No change
