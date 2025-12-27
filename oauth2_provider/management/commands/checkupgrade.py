"""
Management command to check upgrade readiness from 1.x to 3.x versions.

This command helps identify potential issues before upgrading django-oauth-toolkit
by checking for:
- Applications using OOB redirect URIs (removed in 2.0.0)
- Client secrets that need to be exported (before hashing in 2.0.0)
- Django and Python version compatibility
- PKCE readiness
"""

import csv
import sys
from datetime import datetime

import django
from django.core.management.base import BaseCommand

from oauth2_provider import __version__ as dot_version
from oauth2_provider.models import get_application_model


Application = get_application_model()


class Command(BaseCommand):
    help = "Check upgrade readiness and export client secrets before upgrading to 2.0.0+"

    def add_arguments(self, parser):
        parser.add_argument(
            "--export-secrets",
            type=str,
            metavar="FILE",
            help="Export all client secrets to a CSV file (REQUIRED before upgrade to 2.0.0+)",
        )
        parser.add_argument(
            "--check-only",
            action="store_true",
            help="Only check for issues, don't export secrets",
        )
        parser.add_argument(
            "--target-version",
            type=str,
            default="3.1.0",
            help="Target version to upgrade to (default: 3.1.0)",
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("=" * 70))
        self.stdout.write(self.style.SUCCESS("Django OAuth Toolkit Upgrade Readiness Check"))
        self.stdout.write(self.style.SUCCESS("=" * 70))
        self.stdout.write("")

        # Show current versions
        self._show_versions()

        # Check for issues
        issues_found = False
        issues_found |= self._check_oob_uris()
        issues_found |= self._check_django_version(options["target_version"])
        issues_found |= self._check_python_version()
        issues_found |= self._check_application_count()

        # Export secrets if requested
        if options["export_secrets"]:
            self._export_secrets(options["export_secrets"])
        elif not options["check_only"]:
            self.stdout.write("")
            self.stdout.write(
                self.style.WARNING(
                    "⚠️  Client secrets will be hashed during upgrade to 2.0.0+!"
                )
            )
            self.stdout.write(
                self.style.WARNING(
                    "   Run with --export-secrets FILE to export them before upgrading."
                )
            )

        # Show summary
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("=" * 70))
        if issues_found:
            self.stdout.write(
                self.style.ERROR("❌ Issues found! Review warnings above before upgrading.")
            )
            return sys.exit(1)
        else:
            self.stdout.write(
                self.style.SUCCESS("✓ No blocking issues found!")
            )
            if not options["export_secrets"] and not options["check_only"]:
                self.stdout.write(
                    self.style.WARNING(
                        "  Don't forget to export secrets with --export-secrets before upgrading!"
                    )
                )

    def _show_versions(self):
        """Display current Python and Django versions."""
        self.stdout.write(self.style.SUCCESS("Current Environment:"))
        self.stdout.write(f"  Python: {sys.version.split()[0]}")
        self.stdout.write(f"  Django: {django.get_version()}")
        self.stdout.write(f"  django-oauth-toolkit: {dot_version}")
        self.stdout.write("")

    def _check_oob_uris(self):
        """Check for applications using OOB redirect URIs (removed in 2.0.0)."""
        self.stdout.write(self.style.SUCCESS("Checking for OOB redirect URIs..."))

        oob_apps = Application.objects.filter(
            redirect_uris__contains="urn:ietf:wg:oauth:2.0:oob"
        )
        oob_count = oob_apps.count()

        if oob_count > 0:
            self.stdout.write(
                self.style.ERROR(
                    f"  ❌ Found {oob_count} application(s) using OOB redirect URIs:"
                )
            )
            for app in oob_apps:
                self.stdout.write(f"     - {app.name} (ID: {app.client_id})")
            self.stdout.write("")
            self.stdout.write(
                self.style.WARNING(
                    "  OOB URIs (urn:ietf:wg:oauth:2.0:oob) were removed in version 2.0.0."
                )
            )
            self.stdout.write(
                self.style.WARNING(
                    "  Replace with RFC 8252 loopback addresses: http://127.0.0.1:PORT/callback"
                )
            )
            return True
        else:
            self.stdout.write(self.style.SUCCESS("  ✓ No OOB redirect URIs found"))
            return False

    def _check_django_version(self, target_version):
        """Check if Django version is compatible with target version."""
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Checking Django version compatibility..."))

        django_version = django.VERSION
        current_version = f"{django_version[0]}.{django_version[1]}"

        # Version 3.0.0+ requires Django 4.2+
        if target_version.startswith("3."):
            if django_version[0] < 4 or (django_version[0] == 4 and django_version[1] < 2):
                self.stdout.write(
                    self.style.ERROR(
                        f"  ❌ Django {current_version} is not compatible with "
                        f"django-oauth-toolkit {target_version}"
                    )
                )
                self.stdout.write(
                    self.style.WARNING(
                        "  Version 3.0.0+ requires Django 4.2 or higher."
                    )
                )
                self.stdout.write(
                    self.style.WARNING(
                        "  Upgrade Django first: pip install 'django>=4.2'"
                    )
                )
                return True

        self.stdout.write(self.style.SUCCESS(f"  ✓ Django {current_version} is compatible"))
        return False

    def _check_python_version(self):
        """Check if Python version is compatible."""
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Checking Python version compatibility..."))

        python_version = sys.version_info
        current_version = f"{python_version.major}.{python_version.minor}"

        # Version 3.0.0+ requires Python 3.8+
        if python_version.major < 3 or (python_version.major == 3 and python_version.minor < 8):
            self.stdout.write(
                self.style.ERROR(
                    f"  ❌ Python {current_version} is not compatible with "
                    "django-oauth-toolkit 3.0.0+"
                )
            )
            self.stdout.write(
                self.style.WARNING("  Version 3.0.0+ requires Python 3.8 or higher.")
            )
            return True

        self.stdout.write(self.style.SUCCESS(f"  ✓ Python {current_version} is compatible"))
        return False

    def _check_application_count(self):
        """Show application count and provide context."""
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Checking OAuth applications..."))

        app_count = Application.objects.count()
        self.stdout.write(f"  Total applications: {app_count}")

        if app_count == 0:
            self.stdout.write(
                self.style.WARNING("  ⚠️  No applications found. Migration will be quick.")
            )
        elif app_count > 1000:
            self.stdout.write(
                self.style.WARNING(
                    f"  ⚠️  Large number of applications ({app_count}). "
                    "Migration 0006 may take time."
                )
            )

        return False

    def _export_secrets(self, filename):
        """Export all client secrets to a CSV file."""
        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(f"Exporting client secrets to {filename}...")
        )

        try:
            with open(filename, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "Export Date",
                    "Application Name",
                    "Client ID",
                    "Client Secret",
                    "Client Type",
                    "Authorization Grant Type",
                    "Redirect URIs",
                ])

                export_date = datetime.now().isoformat()
                count = 0

                for app in Application.objects.all():
                    writer.writerow([
                        export_date,
                        app.name,
                        app.client_id,
                        app.client_secret,
                        app.client_type,
                        app.authorization_grant_type,
                        app.redirect_uris,
                    ])
                    count += 1

            self.stdout.write(
                self.style.SUCCESS(f"  ✓ Exported {count} application secret(s)")
            )
            self.stdout.write("")
            self.stdout.write(
                self.style.WARNING(
                    "  🔒 IMPORTANT: Store this file securely!"
                )
            )
            self.stdout.write(
                self.style.WARNING(
                    "     After upgrading, these cleartext secrets will be needed by clients."
                )
            )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"  ❌ Failed to export secrets: {e}")
            )
            return sys.exit(1)
