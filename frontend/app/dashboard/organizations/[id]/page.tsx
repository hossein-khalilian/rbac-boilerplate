"use client"

import { useEffect, useState, useCallback } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { apiClient, type Organization } from '@/lib/api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { useToast } from '@/hooks/use-toast';
import { ArrowLeft, UserPlus, Trash2, Shield } from 'lucide-react';

export default function OrganizationDetailPage() {
  const params = useParams();
  const router = useRouter();
  const orgId = params.id as string;
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [members, setMembers] = useState<any[]>([]);
  const [permissions, setPermissions] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [addMemberOpen, setAddMemberOpen] = useState(false);
  const { toast } = useToast();

  const [newMemberEmail, setNewMemberEmail] = useState('');
  const [newMemberRole, setNewMemberRole] = useState('');

  const fetchData = useCallback(async () => {
    try {
      const [org, membersData, perms] = await Promise.all([
        apiClient.getOrganization(orgId).catch(() => null),
        apiClient.getOrgMembers(orgId).catch(() => ({ members: [], count: 0 })),
        apiClient.getOrgPermissions(orgId).catch(() => null),
      ]);

      setOrganization(org);
      setMembers(membersData.members);
      setPermissions(perms);
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to fetch organization data",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  }, [orgId, toast]);

  useEffect(() => {
    if (orgId) {
      fetchData();
    }
  }, [orgId, fetchData]);

  const handleAddMember = async () => {
    if (!newMemberEmail || !newMemberRole) return;
    try {
      await apiClient.addOrgMember(orgId, newMemberEmail, newMemberRole);
      toast({
        title: "Success",
        description: "Member added successfully",
      });
      setAddMemberOpen(false);
      setNewMemberEmail('');
      setNewMemberRole('');
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to add member",
        variant: "destructive",
      });
    }
  };

  const handleRemoveMember = async (userEmail: string) => {
    if (!confirm(`Are you sure you want to remove ${userEmail}?`)) return;
    try {
      await apiClient.removeOrgMember(orgId, userEmail);
      toast({
        title: "Success",
        description: "Member removed successfully",
      });
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to remove member",
        variant: "destructive",
      });
    }
  };

  const handleUpdateRole = async (userEmail: string, newRole: string) => {
    try {
      await apiClient.updateOrgMemberRole(orgId, userEmail, newRole);
      toast({
        title: "Success",
        description: "Member role updated successfully",
      });
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to update role",
        variant: "destructive",
      });
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-gray-900"></div>
      </div>
    );
  }

  if (!organization) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Organization Not Found</CardTitle>
          <CardDescription>The organization you&apos;re looking for doesn&apos;t exist or you don&apos;t have access to it.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const canManageMembers = permissions?.permissions?.members?.create || permissions?.permissions?.members?.update || permissions?.permissions?.members?.delete;

  return (
    <div>
      <Button variant="ghost" onClick={() => router.back()} className="mb-4">
        <ArrowLeft className="mr-2 h-4 w-4" />
        Back
      </Button>
      <h1 className="text-3xl font-bold mb-6">{organization.name}</h1>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Organization Details</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <div>
              <Label>Name</Label>
              <p className="text-sm font-medium">{organization.name}</p>
            </div>
            <div>
              <Label>Description</Label>
              <p className="text-sm">{organization.description || 'No description'}</p>
            </div>
            <div>
              <Label>Owner</Label>
              <p className="text-sm">{organization.owner_email || organization.owner_id || 'Unknown'}</p>
            </div>
            {organization.user_role && (
              <div>
                <Label>Your Role</Label>
                <p className="text-sm font-medium">{organization.user_role}</p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex justify-between items-center">
              <div>
                <CardTitle>Members</CardTitle>
                <CardDescription>{members.length} members</CardDescription>
              </div>
              {canManageMembers && (
                <Dialog open={addMemberOpen} onOpenChange={setAddMemberOpen}>
                  <DialogTrigger asChild>
                    <Button size="sm">
                      <UserPlus className="mr-2 h-4 w-4" />
                      Add Member
                    </Button>
                  </DialogTrigger>
                  <DialogContent>
                    <DialogHeader>
                      <DialogTitle>Add Member</DialogTitle>
                      <DialogDescription>Add a new member to this organization.</DialogDescription>
                    </DialogHeader>
                    <div className="grid gap-4 py-4">
                      <div className="grid gap-2">
                        <Label htmlFor="memberEmail">Email</Label>
                        <Input
                          id="memberEmail"
                          type="email"
                          value={newMemberEmail}
                          onChange={(e) => setNewMemberEmail(e.target.value)}
                          placeholder="user@example.com"
                        />
                      </div>
                      <div className="grid gap-2">
                        <Label>Role</Label>
                        <Select value={newMemberRole} onValueChange={setNewMemberRole}>
                          <SelectTrigger>
                            <SelectValue placeholder="Select a role" />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="org_admin">Admin</SelectItem>
                            <SelectItem value="org_member">Member</SelectItem>
                            <SelectItem value="org_viewer">Viewer</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                    </div>
                    <DialogFooter>
                      <Button onClick={handleAddMember}>Add</Button>
                    </DialogFooter>
                  </DialogContent>
                </Dialog>
              )}
            </div>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {members.map((member: any) => (
                <div key={member.user_email} className="flex items-center justify-between p-2 border rounded">
                  <div>
                    <p className="font-medium">{member.user_email}</p>
                    <p className="text-xs text-muted-foreground">{member.role}</p>
                  </div>
                  {canManageMembers && (
                    <div className="flex gap-2">
                      <Select
                        value={member.role}
                        onValueChange={(newRole) => handleUpdateRole(member.user_email, newRole)}
                      >
                        <SelectTrigger className="w-32">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="org_admin">Admin</SelectItem>
                          <SelectItem value="org_member">Member</SelectItem>
                          <SelectItem value="org_viewer">Viewer</SelectItem>
                        </SelectContent>
                      </Select>
                      <Button
                        variant="destructive"
                        size="sm"
                        onClick={() => handleRemoveMember(member.user_email)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {permissions && (
        <Card className="mt-6">
          <CardHeader>
            <CardTitle>Your Permissions</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {Object.entries(permissions.permissions || {}).map(([resource, actions]: [string, any]) => (
                <div key={resource}>
                  <p className="font-medium capitalize mb-2">{resource}</p>
                  <div className="space-y-1">
                    {Object.entries(actions).map(([action, allowed]: [string, any]) => (
                      <div key={action} className="flex items-center gap-2">
                        <span className={`h-2 w-2 rounded-full ${allowed ? 'bg-green-500' : 'bg-gray-300'}`} />
                        <span className="text-sm capitalize">{action}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}


