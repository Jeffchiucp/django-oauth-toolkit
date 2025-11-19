================================================
Upgrade Guide: django-oauth-toolkit 1.4.0 → 1.7.1
================================================

This guide helps you safely upgrade from version 1.4.0 to 1.7.1.

Overview
========

**Good news:** Upgrading from 1.4.0 → 1.7.1 is relatively safe with minimal breaking changes:

* Database migrations are additive and reversible
* New features are optional
* Most changes are bug fixes and enhancements
* No data transformations
* No irreversible migrations
* No API removals

Risk Assessment
===============

+-----------------+-------------+------------------------+-------------+
| From → To       | Migrations  | Breaking Changes       | Risk Level  |
+=================+=============+========================+=============+
| 1.4.0 → 1.5.0   | 1 (0004)    | None                   | 🟢 Low      |
+-----------------+-------------+------------------------+-------------+
| 1.5.0 → 1.6.0   | 1 (0005)    | Python/Django versions | 🟡 Medium   |
+-----------------+-------------+------------------------+-------------+
| 1.6.0 → 1.7.0   | 0           | Introspection behavior | 🟢 Low      |
+-----------------+-------------+------------------------+-------------+
| 1.7.0 → 1.7.1   | 0           | Celery task removed    | 🟢 Low      |
+-----------------+-------------+------------------------+-------------+
| **1.4.0 → 1.7.1** | **2 total** | **Minor**            | **🟢 Low**  |
+-----------------+-------------+------------------------+-------------+

Version Compatibility Changes
==============================

Python Version Requirements
---------------------------

**Version 1.4.1 (2021-03-12)**
  ❌ **DROPPED:** Python 3.5

  ✅ **SUPPORTED:** Python 3.6, 3.7, 3.8, 3.9

**Version 1.6.0 (2021-12-19)**
  ❌ **DROPPED:** Python 3.6

  ✅ **SUPPORTED:** Python 3.7, 3.8, 3.9

**Action Required:**

.. code-block:: bash

    # Check your Python version
    python --version

    # Must be 3.7 or higher for v1.6.0+

Django Version Requirements
---------------------------

**Version 1.6.0 (2021-12-19)**
  ❌ **DROPPED:** Django 3.0, 3.1

  ✅ **SUPPORTED:** Django 2.2 (LTS), 3.2 (LTS), 4.0

**Version 1.6.1 (2021-12-23)**
  ⚠️ **IMPORTANT:** Only Django 4.0.1+ supported

  ❌ Django 4.0.0 has a regression, use 4.0.1+

**Action Required:**

.. code-block:: bash

    # Check your Django version
    python manage.py --version

    # If using Django 4.0, upgrade to 4.0.1+
    pip install "Django>=4.0.1"

Database Migrations
===================

Two new migrations are required between 1.4.0 and 1.7.1:

Migration 0004: OIDC Support (v1.5.0)
-------------------------------------

**File:** ``0004_auto_20200902_2022.py``

**What it does:**

* Creates new ``IDToken`` model
* Adds ``algorithm`` field to Application model (for OIDC signing)
* Adds ``id_token`` field to AccessToken model
* Adds ``nonce`` and ``claims`` fields to Grant model
* Adds 'openid-hybrid' grant type option

**Impact:** Required if you plan to use OIDC features

**Reversibility:** ✅ Fully reversible

Migration 0005: Django 4.0 Compatibility (v1.6.2)
--------------------------------------------------

**File:** ``0005_auto_20211222_2352.py``

**What it does:**

* Alters ``user`` field on AccessToken model
* Alters ``user`` field on Application model
* Alters ``user`` field on Grant model
* Alters ``user`` field on IDToken model
* Alters ``user`` field on RefreshToken model

**Purpose:** Changes ``related_name`` from hardcoded values to use ``%(app_label)s_%(class)s`` pattern. This was triggered by Django 4.0's improved migrations autodetector.

**Impact:** Required for Django 4.0+ compatibility

**Reversibility:** ✅ Fully reversible

Running Migrations
------------------

.. code-block:: bash

    # Apply all pending migrations
    python manage.py migrate oauth2_provider

    # Expected output:
    # Running migrations:
    #   Applying oauth2_provider.0004_auto_20200902_2022... OK
    #   Applying oauth2_provider.0005_auto_20211222_2352... OK

    # Alternative: Apply migrations up to 0005 specifically
    python manage.py migrate oauth2_provider 0005

Behavioral Changes
==================

1. Middleware Change (v1.4.1)
-----------------------------

**What Changed:**

``OAuth2TokenMiddleware`` was converted from old-style to new-style middleware and no longer extends ``MiddlewareMixin``.

**Impact:**

* ✅ **No action required** if you're just using the middleware in ``MIDDLEWARE`` settings
* ⚠️ **Action required** if you subclassed or customized ``OAuth2TokenMiddleware``

**Before (1.4.0):**

.. code-block:: python

    # Old-style middleware extending MiddlewareMixin
    class OAuth2TokenMiddleware(MiddlewareMixin):
        ...

**After (1.4.1):**

.. code-block:: python

    # New-style middleware (pure WSGI middleware)
    class OAuth2TokenMiddleware:
        def __init__(self, get_response):
            self.get_response = get_response

**Migration Example:**

.. code-block:: python

    # BAD - This will break in 1.4.1+
    class MyCustomMiddleware(OAuth2TokenMiddleware):
        def process_request(self, request):  # Old style
            ...

    # GOOD - Update to new style
    class MyCustomMiddleware(OAuth2TokenMiddleware):
        def __init__(self, get_response):
            super().__init__(get_response)

        def __call__(self, request):
            # Your code here
            response = self.get_response(request)
            return response

2. Stricter redirect_uri Validation (v1.6.0)
---------------------------------------------

**What Changed:**

If multiple ``redirect_uris`` are registered, the ``redirect_uri`` parameter is now **required** in authorization requests.

**RFC Compliance:** Per `RFC6749 section 3.1.2.3 <https://datatracker.ietf.org/doc/html/rfc6749#section-3.1.2.3>`_

**Before (1.5.0):**

.. code-block:: python

    # Application with multiple redirect URIs
    Application.objects.create(
        redirect_uris="https://app.com/callback1 https://app.com/callback2",
        ...
    )

    # Authorization request without redirect_uri would succeed
    # GET /authorize?client_id=...&response_type=code
    # Would use first URI by default

**After (1.6.0):**

.. code-block:: python

    # Application with multiple redirect URIs
    Application.objects.create(
        redirect_uris="https://app.com/callback1 https://app.com/callback2",
        ...
    )

    # Authorization request without redirect_uri will FAIL
    # GET /authorize?client_id=...&response_type=code
    # ERROR: redirect_uri is required

    # Must specify which one to use
    # GET /authorize?client_id=...&response_type=code&redirect_uri=https://app.com/callback1
    # SUCCESS

**Action Required:**

Update your OAuth clients to always include ``redirect_uri`` parameter if you have multiple URIs registered.

3. Token Introspection Response (v1.7.0)
-----------------------------------------

**What Changed:**

Introspecting a nonexistent token now returns ``200 OK`` with ``{"active": false}`` instead of ``401 Unauthorized``.

**RFC Compliance:** Per `RFC 7662 section 2.2 <https://datatracker.ietf.org/doc/html/rfc7662#section-2.2>`_

**Before (1.6.3):**

.. code-block:: http

    POST /introspect/
    {
      "token": "nonexistent_token"
    }

    HTTP 401 Unauthorized

**After (1.7.0):**

.. code-block:: http

    POST /introspect/
    {
      "token": "nonexistent_token"
    }

    HTTP 200 OK
    {
      "active": false
    }

**Impact:**

* ✅ **Most code unaffected** - proper introspection clients check ``active: false``
* ⚠️ **Check your code** if you rely on 401 status for invalid tokens

**Migration Example:**

.. code-block:: python

    # BAD - Relying on status code
    response = requests.post('/introspect/', data={'token': token})
    if response.status_code == 401:
        # Token is invalid

    # GOOD - Check "active" field
    response = requests.post('/introspect/', data={'token': token})
    data = response.json()
    if not data.get('active', False):
        # Token is invalid or doesn't exist

4. Celery Integration (v1.7.0 → v1.7.1)
----------------------------------------

**What Changed:**

Celery auto-discovery support was added in v1.7.0 but removed in v1.7.1 due to conflicts with Huey task queue.

**Impact:**

* ⚠️ **Only affects you** if you started using v1.7.0 and relied on the built-in Celery task
* ✅ **No impact** if you never used it

**Action Required (if affected):**

Create your own Celery task for clearing expired tokens:

.. code-block:: python

    # myapp/tasks.py
    from celery import shared_task
    from oauth2_provider.models import clear_expired

    @shared_task
    def clear_expired_oauth_tokens():
        """Clear expired OAuth2 tokens"""
        clear_expired()

New Features (Optional)
=======================

1. OpenID Connect (OIDC) Support (v1.5.0)
------------------------------------------

**Added:**

* IDToken model (migration 0004)
* ``algorithm`` field on Application
* OIDC discovery endpoints
* ``nonce`` and ``claims`` support

**Action Required:** None (optional feature)

**Documentation:** See :doc:`oidc` for details

2. Loopback Redirect URIs (v1.6.0)
-----------------------------------

**Added:**

Support for random ports on loopback URIs per RFC 8252:

.. code-block:: python

    # Now supports any port for loopback URIs
    redirect_uris = "http://127.0.0.1:54321/callback"  # Any port works
    redirect_uris = "http://localhost:8080/callback"    # Any port works

**Action Required:** None (enhancement)

3. Batch Token Deletion (v1.7.0)
---------------------------------

**Added:**

New settings for improved performance when clearing expired tokens:

.. code-block:: python

    OAUTH2_PROVIDER = {
        'CLEAR_EXPIRED_TOKENS_BATCH_SIZE': 10000,
        'CLEAR_EXPIRED_TOKENS_BATCH_INTERVAL': 0,
    }

**Action Required:** None (optional optimization)

Upgrade Checklist
=================

Before Upgrading
----------------

1. ☐ Check Python version (must be 3.7+)

   .. code-block:: bash

       python --version

2. ☐ Check Django version (must be 3.2 or 4.0.1+)

   .. code-block:: bash

       python manage.py --version

3. ☐ Backup your database

   .. code-block:: bash

       # PostgreSQL
       pg_dump mydb > backup_$(date +%Y%m%d).sql

       # MySQL
       mysqldump mydb > backup_$(date +%Y%m%d).sql

       # SQLite
       cp db.sqlite3 db.sqlite3.backup

4. ☐ Review custom middleware (if any)

   * Check if you have custom middleware extending ``OAuth2TokenMiddleware``
   * Update to new-style middleware if needed

5. ☐ Check if you use multiple ``redirect_uris``

   * Review OAuth client applications
   * Prepare to update clients to include ``redirect_uri`` parameter

During Upgrade
--------------

1. **Upgrade package:**

   .. code-block:: bash

       pip install django-oauth-toolkit==1.7.1

2. **Run migrations:**

   .. code-block:: bash

       python manage.py migrate oauth2_provider

       # Expected migrations:
       # - 0004_auto_20200902_2022 (OIDC)
       # - 0005_auto_20211222_2352 (Django 4.0)

3. **Verify migrations:**

   .. code-block:: bash

       python manage.py showmigrations oauth2_provider

       # Expected output:
       # oauth2_provider
       #  [X] 0001_initial
       #  [X] 0002_auto_20190406_1805
       #  [X] 0003_auto_20201211_1314
       #  [X] 0004_auto_20200902_2022
       #  [X] 0005_auto_20211222_2352

After Upgrading
---------------

1. ☐ Update OAuth clients to include ``redirect_uri`` if multiple registered

   * Review all client applications with multiple redirect URIs
   * Update client code to always send ``redirect_uri`` parameter

2. ☐ Update introspection clients to check ``active`` field

   * Review code that calls the introspection endpoint
   * Update to check ``active`` field instead of HTTP status code

3. ☐ Test authorization flow

   .. code-block:: bash

       # Test authorization code flow
       # Test implicit flow (if used)
       # Test client credentials flow (if used)

4. ☐ Test token introspection

   .. code-block:: bash

       # Test with valid token
       # Test with invalid token
       # Test with expired token

5. ☐ Remove Celery task reference (if you used v1.7.0)

   * Replace with custom task implementation if needed

6. ☐ Review application logs for any warnings or errors

Troubleshooting
===============

Issue: Migration 0004 fails with "relation already exists"
-----------------------------------------------------------

**Symptom:**

.. code-block:: text

    django.db.utils.ProgrammingError: relation "oauth2_provider_idtoken" already exists

**Cause:** You may have manually created the IDToken table or are upgrading from a fork.

**Solution:**

.. code-block:: bash

    # Fake the migration
    python manage.py migrate oauth2_provider 0004 --fake

Issue: Migration 0005 fails with "column does not exist"
---------------------------------------------------------

**Symptom:**

.. code-block:: text

    django.db.utils.ProgrammingError: column "user_id" does not exist

**Cause:** Database schema is out of sync with migrations.

**Solution:**

1. Check which migrations are actually applied:

   .. code-block:: bash

       python manage.py showmigrations oauth2_provider

2. If earlier migrations are missing, apply them first:

   .. code-block:: bash

       python manage.py migrate oauth2_provider 0004

3. Then apply 0005:

   .. code-block:: bash

       python manage.py migrate oauth2_provider 0005

Issue: OAuth clients failing after upgrade
-------------------------------------------

**Symptom:**

.. code-block:: text

    {"error": "invalid_request", "error_description": "redirect_uri is required"}

**Cause:** You have multiple redirect URIs registered and clients are not sending ``redirect_uri`` parameter.

**Solution:**

Update your OAuth clients to include the ``redirect_uri`` parameter in authorization requests:

.. code-block:: python

    # Update authorization URL
    auth_url = (
        "https://example.com/oauth/authorize/"
        "?client_id={client_id}"
        "&response_type=code"
        "&redirect_uri={redirect_uri}"  # Add this
        "&scope=read+write"
    )

Issue: Introspection endpoint returning different status codes
---------------------------------------------------------------

**Symptom:**

Your code expects ``401`` for invalid tokens but now receives ``200``.

**Cause:** RFC compliance change in v1.7.0.

**Solution:**

Update your introspection client code to check the ``active`` field:

.. code-block:: python

    response = requests.post('/introspect/', data={'token': token})
    data = response.json()

    if data.get('active', False):
        # Token is valid
        print(f"Token valid for user: {data.get('username')}")
    else:
        # Token is invalid or doesn't exist
        print("Token is not active")

Rollback Procedure
==================

If you need to rollback to 1.4.0:

1. **Rollback migrations:**

   .. code-block:: bash

       python manage.py migrate oauth2_provider 0003

2. **Downgrade package:**

   .. code-block:: bash

       pip install django-oauth-toolkit==1.4.0

3. **Restore database backup (if needed):**

   .. code-block:: bash

       # PostgreSQL
       psql mydb < backup.sql

       # MySQL
       mysql mydb < backup.sql

       # SQLite
       cp db.sqlite3.backup db.sqlite3

**Note:** Migrations 0004 and 0005 are fully reversible with no data loss.

Further Reading
===============

* :doc:`changelog` - Complete changelog for all versions
* :doc:`oidc` - OpenID Connect documentation
* :doc:`management_commands` - Management commands including ``cleartokens``
* :doc:`getting_started` - Getting started guide

Support
=======

If you encounter issues during the upgrade:

* Check the `GitHub Issues <https://github.com/django-oauth/django-oauth-toolkit/issues>`_
* Review the `Discussion Forum <https://github.com/django-oauth/django-oauth-toolkit/discussions>`_
* Consult the `Documentation <https://django-oauth-toolkit.readthedocs.io/>`_
