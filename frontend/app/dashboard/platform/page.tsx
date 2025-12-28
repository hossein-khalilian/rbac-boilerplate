"use client"

import { useEffect, useState, useCallback } from 'react';
import { apiClient, type User, type Organization, type Permission } from '@/lib/api';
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
import { useAuth } from '@/contexts/auth-context';
import { Plus, Trash2, Shield, UserPlus, UserMinus, X } from 'lucide-react';

export default function PlatformPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [permissions, setPermissions] = useState<Permission | null>(null);
  const [loading, setLoading] = useState(true);
  const [createUserOpen, setCreateUserOpen] = useState(false);
  const [createOrgOpen, setCreateOrgOpen] = useState(false);
  const [assignRoleOpen, setAssignRoleOpen] = useState<string | null>(null);
  const [removeRoleOpen, setRemoveRoleOpen] = useState<string | null>(null);
  const [deleteUserOpen, setDeleteUserOpen] = useState<string | null>(null);
  const [selectedRoleToRemove, setSelectedRoleToRemove] = useState('');
  const { toast } = useToast();
  const { user: currentUser } = useAuth();

  const [newUserEmail, setNewUserEmail] = useState('');
  const [newUserPassword, setNewUserPassword] = useState('');
  const [newOrgName, setNewOrgName] = useState('');
  const [newOrgOwnerId, setNewOrgOwnerId] = useState('');
  const [newOrgDescription, setNewOrgDescription] = useState('');
  const [selectedRole, setSelectedRole] = useState('');

  const fetchData = useCallback(async () => {
    try {
      const [usersData, orgsData, perms] = await Promise.all([
        apiClient.listUsers().catch(() => ({ users: [], count: 0 })),
        apiClient.listOrganizations().catch(() => ({ organizations: [], count: 0 })),
        apiClient.getPlatformPermissions().catch(() => null),
      ]);

      // Ensure platform_roles is always an array
      const usersWithRoles = usersData.users.map((user: User) => ({
        ...user,
        platform_roles: user.platform_roles || []
      }));
      setUsers(usersWithRoles);
      setOrganizations(orgsData.organizations);
      setPermissions(perms);
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to fetch data",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleCreateUser = async () => {
    try {
      await apiClient.createUser(newUserEmail, newUserPassword);
      toast({
        title: "Success",
        description: "User created successfully",
      });
      setCreateUserOpen(false);
      setNewUserEmail('');
      setNewUserPassword('');
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to create user",
        variant: "destructive",
      });
    }
  };

  const handleCreateOrganization = async () => {
    if (!newOrgOwnerId) {
      toast({
        title: "Error",
        description: "Please select an owner",
        variant: "destructive",
      });
      return;
    }
    try {
      await apiClient.createOrganization(newOrgName, newOrgOwnerId, newOrgDescription);
      toast({
        title: "Success",
        description: "Organization created successfully",
      });
      setCreateOrgOpen(false);
      setNewOrgName('');
      setNewOrgOwnerId('');
      setNewOrgDescription('');
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to create organization",
        variant: "destructive",
      });
    }
  };

  const handleAssignRole = async (userEmail: string) => {
    if (!selectedRole) return;
    try {
      await apiClient.assignPlatformRole(userEmail, selectedRole);
      toast({
        title: "Success",
        description: `Role ${selectedRole} assigned successfully`,
      });
      setAssignRoleOpen(null);
      setSelectedRole('');
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to assign role",
        variant: "destructive",
      });
    }
  };

  const handleRemoveRole = async (userEmail: string) => {
    if (!selectedRoleToRemove) return;
    try {
      await apiClient.removePlatformRole(userEmail, selectedRoleToRemove);
      toast({
        title: "Success",
        description: `Role ${selectedRoleToRemove} removed successfully`,
      });
      setRemoveRoleOpen(null);
      setSelectedRoleToRemove('');
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to remove role",
        variant: "destructive",
      });
    }
  };

  const handleMakeOwner = async (userEmail: string) => {
    try {
      await apiClient.makePlatformOwner(userEmail);
      toast({
        title: "Success",
        description: "User is now a platform owner",
      });
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to make user owner",
        variant: "destructive",
      });
    }
  };

  const handleRemoveOwner = async (userEmail: string) => {
    try {
      await apiClient.removePlatformOwner(userEmail);
      toast({
        title: "Success",
        description: "Platform owner status removed successfully",
      });
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to remove platform owner status",
        variant: "destructive",
      });
    }
  };

  const handleDeleteUser = async (userEmail: string) => {
    try {
      await apiClient.deleteUser(userEmail);
      toast({
        title: "Success",
        description: "User deleted successfully",
      });
      setDeleteUserOpen(null);
      fetchData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to delete user",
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

  if (!permissions?.is_platform_owner) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Access Denied</CardTitle>
          <CardDescription>You need platform owner privileges to access this page.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-3xl font-bold">Platform Management</h1>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex justify-between items-center">
              <div>
                <CardTitle>Users</CardTitle>
                <CardDescription>Manage platform users</CardDescription>
              </div>
              <Dialog open={createUserOpen} onOpenChange={setCreateUserOpen}>
                <DialogTrigger asChild>
                  <Button size="sm">
                    <UserPlus className="mr-2 h-4 w-4" />
                    Create User
                  </Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Create New User</DialogTitle>
                    <DialogDescription>Create a new platform user account.</DialogDescription>
                  </DialogHeader>
                  <div className="grid gap-4 py-4">
                    <div className="grid gap-2">
                      <Label htmlFor="email">Email</Label>
                      <Input
                        id="email"
                        type="email"
                        value={newUserEmail}
                        onChange={(e) => setNewUserEmail(e.target.value)}
                        placeholder="user@example.com"
                      />
                    </div>
                    <div className="grid gap-2">
                      <Label htmlFor="password">Password</Label>
                      <Input
                        id="password"
                        type="password"
                        value={newUserPassword}
                        onChange={(e) => setNewUserPassword(e.target.value)}
                        minLength={6}
                      />
                    </div>
                  </div>
                  <DialogFooter>
                    <Button onClick={handleCreateUser}>Create</Button>
                  </DialogFooter>
                </DialogContent>
              </Dialog>
            </div>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {users.map((user) => {
                const isCurrentUser = currentUser?.payload?.email === user.email;
                return (
                  <div key={user.email} className="flex items-center justify-between p-2 border rounded">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <p className="font-medium">{user.email}</p>
                        {user.is_platform_owner && (
                          <span className="text-xs px-2 py-0.5 bg-purple-100 text-purple-800 rounded font-medium">
                            Platform Owner
                          </span>
                        )}
                      </div>
                      <div className="flex flex-col gap-1">
                        {user.platform_roles && user.platform_roles.length > 0 ? (
                          <div className="flex gap-1 flex-wrap items-center">
                            <span className="text-xs font-semibold text-muted-foreground">Platform Roles:</span>
                            {user.platform_roles.map((role) => (
                              <span
                                key={role}
                                className="text-xs px-2 py-1 bg-blue-100 text-blue-800 rounded font-medium border border-blue-200"
                                title={role === 'platform_admin' ? 'Full platform management access' : 'Read-only support access'}
                              >
                                {role === 'platform_admin' ? 'Admin' : role === 'platform_support' ? 'Support' : role}
                              </span>
                            ))}
                          </div>
                        ) : (
                          !user.is_platform_owner && (
                            <p className="text-xs text-muted-foreground italic">No platform roles assigned</p>
                          )
                        )}
                      </div>
                    </div>
                    <div className="flex gap-2 flex-wrap">
                      {!user.is_platform_owner && !isCurrentUser && (
                        <>
                          <Dialog open={assignRoleOpen === user.email} onOpenChange={(open) => {
                            setAssignRoleOpen(open ? user.email : null);
                            if (!open) setSelectedRole('');
                          }}>
                            <DialogTrigger asChild>
                              <Button variant="outline" size="sm" title="Assign platform role">
                                <Shield className="h-4 w-4 mr-1" />
                                Assign Role
                              </Button>
                            </DialogTrigger>
                            <DialogContent>
                              <DialogHeader>
                                <DialogTitle>Assign Platform Role</DialogTitle>
                                <DialogDescription>
                                  Assign a platform role to {user.email}
                                  {user.platform_roles && user.platform_roles.length > 0 && (
                                    <span className="block mt-1 text-xs">
                                      Current roles: {user.platform_roles.join(', ')}
                                    </span>
                                  )}
                                </DialogDescription>
                              </DialogHeader>
                              <div className="grid gap-4 py-4">
                                <div className="grid gap-2">
                                  <Label>Select Role</Label>
                                  <Select value={selectedRole} onValueChange={setSelectedRole}>
                                    <SelectTrigger>
                                      <SelectValue placeholder="Choose a role to assign" />
                                    </SelectTrigger>
                                    <SelectContent>
                                      <SelectItem value="platform_admin">
                                        <div>
                                          <div className="font-medium">Platform Admin</div>
                                          <div className="text-xs text-muted-foreground">Full management access</div>
                                        </div>
                                      </SelectItem>
                                      <SelectItem value="platform_support">
                                        <div>
                                          <div className="font-medium">Platform Support</div>
                                          <div className="text-xs text-muted-foreground">Read-only access</div>
                                        </div>
                                      </SelectItem>
                                    </SelectContent>
                                  </Select>
                                </div>
                              </div>
                              <DialogFooter>
                                <Button variant="outline" onClick={() => {
                                  setAssignRoleOpen(null);
                                  setSelectedRole('');
                                }}>
                                  Cancel
                                </Button>
                                <Button onClick={() => handleAssignRole(user.email)} disabled={!selectedRole}>
                                  Assign Role
                                </Button>
                              </DialogFooter>
                            </DialogContent>
                          </Dialog>
                          {user.platform_roles && user.platform_roles.length > 0 && (
                            <Dialog open={removeRoleOpen === user.email} onOpenChange={(open) => {
                              setRemoveRoleOpen(open ? user.email : null);
                              if (!open) setSelectedRoleToRemove('');
                            }}>
                              <DialogTrigger asChild>
                                <Button variant="outline" size="sm" title="Remove platform role">
                                  <X className="h-4 w-4 mr-1" />
                                  Remove Role
                                </Button>
                              </DialogTrigger>
                              <DialogContent>
                                <DialogHeader>
                                  <DialogTitle>Remove Platform Role</DialogTitle>
                                  <DialogDescription>
                                    Remove a platform role from {user.email}
                                  </DialogDescription>
                                </DialogHeader>
                                <div className="grid gap-4 py-4">
                                  <div className="grid gap-2">
                                    <Label>Select Role to Remove</Label>
                                    <Select value={selectedRoleToRemove} onValueChange={setSelectedRoleToRemove}>
                                      <SelectTrigger>
                                        <SelectValue placeholder="Choose a role to remove" />
                                      </SelectTrigger>
                                      <SelectContent>
                                        {user.platform_roles.map((role) => (
                                          <SelectItem key={role} value={role}>
                                            {role === 'platform_admin' ? 'Platform Admin' : role === 'platform_support' ? 'Platform Support' : role}
                                          </SelectItem>
                                        ))}
                                      </SelectContent>
                                    </Select>
                                  </div>
                                </div>
                                <DialogFooter>
                                  <Button variant="outline" onClick={() => {
                                    setRemoveRoleOpen(null);
                                    setSelectedRoleToRemove('');
                                  }}>
                                    Cancel
                                  </Button>
                                  <Button 
                                    variant="destructive" 
                                    onClick={() => handleRemoveRole(user.email)}
                                    disabled={!selectedRoleToRemove}
                                  >
                                    Remove Role
                                  </Button>
                                </DialogFooter>
                              </DialogContent>
                            </Dialog>
                          )}
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => handleMakeOwner(user.email)}
                            title="Make user a platform owner"
                          >
                            <UserPlus className="h-4 w-4 mr-1" />
                            Make Owner
                          </Button>
                        </>
                      )}
                      {user.is_platform_owner && !isCurrentUser && (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleRemoveOwner(user.email)}
                          title="Remove platform owner status"
                        >
                          <UserMinus className="h-4 w-4 mr-1" />
                          Remove Owner
                        </Button>
                      )}
                      {!isCurrentUser && (
                        <Dialog open={deleteUserOpen === user.email} onOpenChange={(open) => setDeleteUserOpen(open ? user.email : null)}>
                          <DialogTrigger asChild>
                            <Button variant="destructive" size="sm" title="Delete user">
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </DialogTrigger>
                          <DialogContent>
                            <DialogHeader>
                              <DialogTitle>Delete User</DialogTitle>
                              <DialogDescription>
                                Are you sure you want to delete {user.email}? This action cannot be undone.
                              </DialogDescription>
                            </DialogHeader>
                            <DialogFooter>
                              <Button variant="outline" onClick={() => setDeleteUserOpen(null)}>
                                Cancel
                              </Button>
                              <Button variant="destructive" onClick={() => handleDeleteUser(user.email)}>
                                Delete
                              </Button>
                            </DialogFooter>
                          </DialogContent>
                        </Dialog>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex justify-between items-center">
              <div>
                <CardTitle>Organizations</CardTitle>
                <CardDescription>Manage platform organizations</CardDescription>
              </div>
              <Dialog open={createOrgOpen} onOpenChange={setCreateOrgOpen}>
                <DialogTrigger asChild>
                  <Button size="sm">
                    <Plus className="mr-2 h-4 w-4" />
                    Create Org
                  </Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Create New Organization</DialogTitle>
                    <DialogDescription>Create a new organization on the platform.</DialogDescription>
                  </DialogHeader>
                  <div className="grid gap-4 py-4">
                    <div className="grid gap-2">
                      <Label htmlFor="orgName">Name</Label>
                      <Input
                        id="orgName"
                        value={newOrgName}
                        onChange={(e) => setNewOrgName(e.target.value)}
                        placeholder="Organization Name"
                      />
                    </div>
                    <div className="grid gap-2">
                      <Label htmlFor="orgOwner">Owner</Label>
                      <Select value={newOrgOwnerId} onValueChange={setNewOrgOwnerId}>
                        <SelectTrigger>
                          <SelectValue placeholder="Select an owner" />
                        </SelectTrigger>
                        <SelectContent>
                          {users.map((user) => (
                            <SelectItem key={user._id} value={user._id}>
                              {user.email}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="grid gap-2">
                      <Label htmlFor="orgDesc">Description</Label>
                      <Input
                        id="orgDesc"
                        value={newOrgDescription}
                        onChange={(e) => setNewOrgDescription(e.target.value)}
                        placeholder="Optional description"
                      />
                    </div>
                  </div>
                  <DialogFooter>
                    <Button onClick={handleCreateOrganization}>Create</Button>
                  </DialogFooter>
                </DialogContent>
              </Dialog>
            </div>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {organizations.map((org) => (
                <div key={org._id} className="p-2 border rounded">
                  <p className="font-medium">{org.name}</p>
                  <p className="text-xs text-muted-foreground">{org.owner_email || org.owner_id || 'Unknown'}</p>
                  {org.description && (
                    <p className="text-sm text-muted-foreground mt-1">{org.description}</p>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}


