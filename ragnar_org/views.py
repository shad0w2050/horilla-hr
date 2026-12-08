"""DRF API views for Organization, Branch, Client, Site, and Security Post management."""

from django.db.models import ProtectedError
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from base.models import Department
from horilla_api.api_methods.base.pagination import HorillaPageNumberPagination

from .models import (
    Branch,
    ClientAccount,
    ClientSite,
    SecurityPost,
    UserBranchScope,
    UserSiteScope,
)
from .permissions import (
    HasBranchScopeAccess,
    assert_branch_access,
    assert_site_access,
    filter_queryset_by_branch,
    get_allowed_site_ids,
)
from .serializers import (
    BranchSerializer,
    ClientAccountSerializer,
    ClientSiteSerializer,
    SecurityPostSerializer,
    UserBranchScopeSerializer,
    UserSiteScopeSerializer,
)


def _get_scoped_object_or_403(model_cls, pk, user, branch_attr="branch_id", role_scopes=None):
    """Fetch object without leaking existence across branch boundaries."""
    obj = model_cls.objects.filter(pk=pk).first()
    if obj is None:
        if user.is_superuser:
            return None, Response(
                {"error": f"{model_cls.__name__} does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return None, Response(
            {"error": "You do not have permission to access this resource."},
            status=status.HTTP_403_FORBIDDEN,
        )
    branch_id = obj
    for part in branch_attr.split("."):
        branch_id = getattr(branch_id, part)
    assert_branch_access(user, branch_id, role_scopes=role_scopes)
    return obj, None


class BranchAPIView(APIView):
    permission_classes = [IsAuthenticated, HasBranchScopeAccess]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = ["code", "name", "city", "province", "dole_region_code"]

    def get(self, request, pk=None):
        if pk is not None:
            branch, err = _get_scoped_object_or_403(Branch, pk, request.user, branch_attr="id")
            if err:
                return err
            return Response(BranchSerializer(branch).data, status=status.HTTP_200_OK)

        qs = filter_queryset_by_branch(
            Branch.objects.select_related("company", "branch_manager").all(),
            request.user,
            branch_lookup="id",
        )
        status_param = request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(BranchSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.add_branch")):
            raise PermissionDenied("Insufficient permissions to create a branch.")
        serializer = BranchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        branch = serializer.save()
        return Response(BranchSerializer(branch).data, status=status.HTTP_201_CREATED)

    def put(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.change_branch")):
            raise PermissionDenied("Insufficient permissions to update a branch.")
        branch, err = _get_scoped_object_or_403(Branch, pk, request.user, branch_attr="id")
        if err:
            return err
        serializer = BranchSerializer(branch, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class UserBranchScopeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def _require_admin(self, user):
        if not (user.is_superuser or user.has_perm("ragnar_org.change_userbranchscope")):
            raise PermissionDenied("Only authorized administrators can manage branch scopes.")

    def get(self, request, pk=None):
        self._require_admin(request.user)
        if pk is not None:
            obj = UserBranchScope.objects.filter(pk=pk).first()
            if not obj:
                return Response({"error": "Not found."}, status=status.HTTP_404_NOT_FOUND)
            return Response(UserBranchScopeSerializer(obj).data)
        qs = UserBranchScope.objects.select_related("user", "branch").all()
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(UserBranchScopeSerializer(page, many=True).data)

    def post(self, request):
        self._require_admin(request.user)
        serializer = UserBranchScopeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save(granted_by=request.user)
        return Response(UserBranchScopeSerializer(obj).data, status=status.HTTP_201_CREATED)


class ClientAccountAPIView(APIView):
    permission_classes = [IsAuthenticated, HasBranchScopeAccess]
    required_role_scopes = ["operations", "management", "finance"]

    def get(self, request, pk=None):
        if pk is not None:
            client, err = _get_scoped_object_or_403(
                ClientAccount,
                pk,
                request.user,
                branch_attr="branch_id",
                role_scopes=self.required_role_scopes,
            )
            if err:
                return err
            return Response(ClientAccountSerializer(client).data, status=status.HTTP_200_OK)

        qs = filter_queryset_by_branch(
            ClientAccount.objects.select_related("branch", "company").all(),
            request.user,
            branch_lookup="branch_id",
            role_scopes=self.required_role_scopes,
        )
        branch_id = request.query_params.get("branch")
        if branch_id:
            qs = qs.filter(branch_id=branch_id)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(ClientAccountSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.add_clientaccount")):
            raise PermissionDenied("Insufficient permissions to create a client account.")
        serializer = ClientAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_branch_access(
            request.user,
            serializer.validated_data["branch"].id,
            role_scopes=self.required_role_scopes,
        )
        client = serializer.save()
        return Response(ClientAccountSerializer(client).data, status=status.HTTP_201_CREATED)

    def put(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.change_clientaccount")):
            raise PermissionDenied("Insufficient permissions to update a client account.")
        client, err = _get_scoped_object_or_403(
            ClientAccount,
            pk,
            request.user,
            branch_attr="branch_id",
            role_scopes=self.required_role_scopes,
        )
        if err:
            return err
        serializer = ClientAccountSerializer(client, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if "branch" in serializer.validated_data:
            assert_branch_access(
                request.user,
                serializer.validated_data["branch"].id,
                role_scopes=self.required_role_scopes,
            )
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class ClientSiteAPIView(APIView):
    permission_classes = [IsAuthenticated, HasBranchScopeAccess]
    required_role_scopes = ["operations", "management", "finance"]

    def get(self, request, pk=None):
        if pk is not None:
            site, err = _get_scoped_object_or_403(
                ClientSite,
                pk,
                request.user,
                branch_attr="branch_id",
                role_scopes=self.required_role_scopes,
            )
            if err:
                return err
            assert_site_access(request.user, site, role_scopes=self.required_role_scopes)
            return Response(ClientSiteSerializer(site).data, status=status.HTTP_200_OK)

        qs = filter_queryset_by_branch(
            ClientSite.objects.select_related("client_account", "branch").all(),
            request.user,
            branch_lookup="branch_id",
            role_scopes=self.required_role_scopes,
        )
        allowed_sites = get_allowed_site_ids(request.user, role_scopes=self.required_role_scopes)
        if allowed_sites is not None:
            qs = qs.filter(id__in=allowed_sites)
        client_id = request.query_params.get("client_account")
        if client_id:
            qs = qs.filter(client_account_id=client_id)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(ClientSiteSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.add_clientsite")):
            raise PermissionDenied("Insufficient permissions to create a client site.")
        serializer = ClientSiteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_branch_access(
            request.user,
            serializer.validated_data["branch"].id,
            role_scopes=self.required_role_scopes,
        )
        site = serializer.save()
        return Response(ClientSiteSerializer(site).data, status=status.HTTP_201_CREATED)

    def put(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.change_clientsite")):
            raise PermissionDenied("Insufficient permissions to update a client site.")
        site, err = _get_scoped_object_or_403(
            ClientSite,
            pk,
            request.user,
            branch_attr="branch_id",
            role_scopes=self.required_role_scopes,
        )
        if err:
            return err
        assert_site_access(request.user, site, role_scopes=self.required_role_scopes)
        serializer = ClientSiteSerializer(site, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class SecurityPostAPIView(APIView):
    permission_classes = [IsAuthenticated, HasBranchScopeAccess]
    required_role_scopes = ["operations", "management"]

    def get(self, request, pk=None):
        if pk is not None:
            post, err = _get_scoped_object_or_403(
                SecurityPost,
                pk,
                request.user,
                branch_attr="client_site.branch_id",
                role_scopes=self.required_role_scopes,
            )
            if err:
                return err
            assert_site_access(request.user, post.client_site, role_scopes=self.required_role_scopes)
            return Response(SecurityPostSerializer(post).data, status=status.HTTP_200_OK)

        qs = filter_queryset_by_branch(
            SecurityPost.objects.select_related("client_site", "client_site__branch").all(),
            request.user,
            branch_lookup="client_site__branch_id",
            role_scopes=self.required_role_scopes,
        )
        allowed_sites = get_allowed_site_ids(request.user, role_scopes=self.required_role_scopes)
        if allowed_sites is not None:
            qs = qs.filter(client_site_id__in=allowed_sites)
        site_id = request.query_params.get("client_site")
        if site_id:
            qs = qs.filter(client_site_id=site_id)
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(SecurityPostSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.add_securitypost")):
            raise PermissionDenied("Insufficient permissions to create a security post.")
        serializer = SecurityPostSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_site_access(
            request.user,
            serializer.validated_data["client_site"],
            role_scopes=self.required_role_scopes,
        )
        post = serializer.save()
        return Response(SecurityPostSerializer(post).data, status=status.HTTP_201_CREATED)

    def put(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.change_securitypost")):
            raise PermissionDenied("Insufficient permissions to update a security post.")
        post, err = _get_scoped_object_or_403(
            SecurityPost,
            pk,
            request.user,
            branch_attr="client_site.branch_id",
            role_scopes=self.required_role_scopes,
        )
        if err:
            return err
        assert_site_access(request.user, post.client_site, role_scopes=self.required_role_scopes)
        serializer = SecurityPostSerializer(post, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.delete_securitypost")):
            raise PermissionDenied("Insufficient permissions to delete a security post.")
        post, err = _get_scoped_object_or_403(
            SecurityPost,
            pk,
            request.user,
            branch_attr="client_site.branch_id",
            role_scopes=self.required_role_scopes,
        )
        if err:
            return err
        try:
            post.delete()
        except ProtectedError:
            return Response(
                {"error": "Cannot delete a security post with historical or active deployments."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserSiteScopeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_org.add_usersitescope")):
            raise PermissionDenied("Only authorized administrators can assign site scopes.")
        serializer = UserSiteScopeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_branch_access(request.user, serializer.validated_data["client_site"].branch_id)
        obj = serializer.save()
        return Response(UserSiteScopeSerializer(obj).data, status=status.HTTP_201_CREATED)


class OrgHierarchyAPIView(APIView):
    """Returns Company -> Branch -> Department / ClientAccount -> ClientSite -> SecurityPost hierarchy."""

    permission_classes = [IsAuthenticated, HasBranchScopeAccess]

    def get(self, request):
        branches = filter_queryset_by_branch(
            Branch.objects.select_related("company").filter(is_active=True),
            request.user,
            branch_lookup="id",
        )
        allowed_sites = get_allowed_site_ids(request.user)
        departments = list(
            Department.objects.values("id", "department")
        )

        tree = []
        for branch in branches:
            clients = ClientAccount.objects.filter(branch=branch, is_active=True)
            client_nodes = []
            for client in clients:
                sites = ClientSite.objects.filter(
                    client_account=client, branch=branch, is_active=True
                )
                if allowed_sites is not None:
                    sites = sites.filter(id__in=allowed_sites)
                site_nodes = []
                for site in sites:
                    posts = list(
                        SecurityPost.objects.filter(client_site=site, is_active=True).values(
                            "id",
                            "post_code",
                            "name",
                            "post_type",
                            "is_armed",
                            "required_headcount_per_shift",
                            "minimum_rank_order",
                            "status",
                        )
                    )
                    site_nodes.append(
                        {
                            "id": site.id,
                            "site_code": site.site_code,
                            "name": site.name,
                            "risk_level": site.risk_level,
                            "status": site.status,
                            "posts": posts,
                        }
                    )
                client_nodes.append(
                    {
                        "id": client.id,
                        "client_code": client.client_code,
                        "name": client.name,
                        "status": client.status,
                        "sites": site_nodes,
                    }
                )
            tree.append(
                {
                    "id": branch.id,
                    "code": branch.code,
                    "name": branch.name,
                    "company_id": branch.company_id,
                    "company_name": branch.company.company,
                    "dole_region_code": branch.dole_region_code,
                    "status": branch.status,
                    "clients": client_nodes,
                }
            )

        return Response(
            {"branches": tree, "departments": departments},
            status=status.HTTP_200_OK,
        )
