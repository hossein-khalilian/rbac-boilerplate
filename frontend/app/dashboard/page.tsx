"use client"

import { useEffect, useState } from 'react';
import { useAuth } from '@/contexts/auth-context';
import { apiClient } from '@/lib/api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Building2, Users, Shield } from 'lucide-react';

export default function DashboardPage() {
  const { user } = useAuth();
  const [stats, setStats] = useState({
    organizations: 0,
    platformUsers: 0,
    isPlatformOwner: false,
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const [orgs, permissions] = await Promise.all([
          apiClient.getMyOrganizations().catch(() => ({ organizations: [], count: 0 })),
          apiClient.getPlatformPermissions().catch(() => ({ is_platform_owner: false, platform_permissions: {} })),
        ]);

        setStats({
          organizations: orgs.count,
          platformUsers: 0,
          isPlatformOwner: permissions.is_platform_owner,
        });

        if (permissions.is_platform_owner) {
          try {
            const users = await apiClient.listUsers();
            setStats((prev) => ({ ...prev, platformUsers: users.count }));
          } catch (error) {
            // Ignore error
          }
        }
      } catch (error) {
        console.error('Failed to fetch stats:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchStats();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-gray-900"></div>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-3xl font-bold mb-6">Dashboard</h1>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">My Organizations</CardTitle>
            <Building2 className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.organizations}</div>
            <p className="text-xs text-muted-foreground">Organizations you belong to</p>
          </CardContent>
        </Card>
        {stats.isPlatformOwner && (
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Platform Users</CardTitle>
              <Users className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stats.platformUsers}</div>
              <p className="text-xs text-muted-foreground">Total platform users</p>
            </CardContent>
          </Card>
        )}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Role</CardTitle>
            <Shield className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {stats.isPlatformOwner ? 'Owner' : 'User'}
            </div>
            <p className="text-xs text-muted-foreground">
              {stats.isPlatformOwner ? 'Platform owner' : 'Regular user'}
            </p>
          </CardContent>
        </Card>
      </div>
      <div className="mt-6">
        <Card>
          <CardHeader>
            <CardTitle>Welcome, {user?.payload?.email}</CardTitle>
            <CardDescription>
              {stats.isPlatformOwner
                ? 'You have platform owner privileges. You can manage users, organizations, and platform settings.'
                : 'You can view and manage your organizations.'}
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    </div>
  );
}


