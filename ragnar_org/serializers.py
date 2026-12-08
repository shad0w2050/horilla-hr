"""DRF serializers for Ragnar Organization, Branches, Clients, Sites, and Posts."""

from rest_framework import serializers

from .models import (
    Branch,
    ClientAccount,
    ClientSite,
    SecurityPost,
    UserBranchScope,
    UserSiteScope,
)


class BranchSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.company", read_only=True)

    class Meta:
        model = Branch
        fields = [
            "id",
            "company",
            "company_name",
            "code",
            "name",
            "dole_region_code",
            "address",
            "city",
            "province",
            "region",
            "postal_code",
            "contact_email",
            "contact_phone",
            "timezone_name",
            "branch_manager",
            "is_head_office",
            "status",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        instance = self.instance or Branch(**attrs)
        if self.instance:
            for k, v in attrs.items():
                setattr(instance, k, v)
        instance.clean()
        return attrs


class UserBranchScopeSerializer(serializers.ModelSerializer):
    branch_code = serializers.CharField(source="branch.code", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = UserBranchScope
        fields = [
            "id",
            "user",
            "username",
            "branch",
            "branch_code",
            "role_scope",
            "can_manage_all_sites",
            "granted_by",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "granted_by", "created_at"]


class ClientAccountSerializer(serializers.ModelSerializer):
    branch_code = serializers.CharField(source="branch.code", read_only=True)

    class Meta:
        model = ClientAccount
        fields = [
            "id",
            "company",
            "branch",
            "branch_code",
            "client_code",
            "name",
            "industry",
            "billing_address",
            "primary_contact_name",
            "primary_contact_email",
            "primary_contact_phone",
            "contract_start_date",
            "contract_end_date",
            "status",
            "service_notes",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        instance = self.instance or ClientAccount(**attrs)
        if self.instance:
            for k, v in attrs.items():
                setattr(instance, k, v)
        instance.clean()
        return attrs


class ClientSiteSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client_account.name", read_only=True)
    branch_code = serializers.CharField(source="branch.code", read_only=True)

    class Meta:
        model = ClientSite
        fields = [
            "id",
            "client_account",
            "client_name",
            "branch",
            "branch_code",
            "site_code",
            "name",
            "address",
            "city",
            "province",
            "dole_region_code",
            "latitude",
            "longitude",
            "geofence_radius_meters",
            "risk_level",
            "site_supervisor",
            "status",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        instance = self.instance or ClientSite(**attrs)
        if self.instance:
            for k, v in attrs.items():
                setattr(instance, k, v)
        instance.clean()
        return attrs


class SecurityPostSerializer(serializers.ModelSerializer):
    site_code = serializers.CharField(source="client_site.site_code", read_only=True)
    site_name = serializers.CharField(source="client_site.name", read_only=True)
    branch_id = serializers.IntegerField(source="client_site.branch_id", read_only=True)

    class Meta:
        model = SecurityPost
        fields = [
            "id",
            "client_site",
            "site_code",
            "site_name",
            "branch_id",
            "post_code",
            "name",
            "post_type",
            "is_armed",
            "required_headcount_per_shift",
            "minimum_rank_order",
            "shift_pattern_notes",
            "special_instructions",
            "status",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        instance = self.instance or SecurityPost(**attrs)
        if self.instance:
            for k, v in attrs.items():
                setattr(instance, k, v)
        instance.clean()
        return attrs


class UserSiteScopeSerializer(serializers.ModelSerializer):
    site_code = serializers.CharField(source="client_site.site_code", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = UserSiteScope
        fields = [
            "id",
            "user",
            "username",
            "client_site",
            "site_code",
            "access_level",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]
