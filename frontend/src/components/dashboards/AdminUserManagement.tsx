import { useEffect, useState } from 'react'
import { LoadingState, ErrorState } from '../Feedback'
import { Search, ChevronDown, Award } from 'lucide-react'
import type { AdminUser, PaginationParams } from '../../types/dashboards'

export default function AdminUserManagement() {
  const [users, setUsers] = useState<AdminUser[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [selectedUser, setSelectedUser] = useState<number | null>(null)
  const [newRole, setNewRole] = useState<string>('')

  useEffect(() => {
    fetchUsers()
  }, [search])

  const fetchUsers = async () => {
    try {
      setLoading(true)
      const params = new URLSearchParams()
      if (search) params.append('search', search)
      params.append('page_size', '50')

      const response = await fetch(`/api/admin/users/?${params}`, {
        headers: { 'Authorization': `Bearer ${localStorage.getItem('access_token')}` },
      })
      if (!response.ok) throw new Error('Failed to load users')
      const data = await response.json()
      setUsers(data.results || data)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load users')
    } finally {
      setLoading(false)
    }
  }

  const handleRoleChange = async (userId: number, role: string, reason: string = '') => {
    try {
      const response = await fetch(`/api/admin/users/${userId}/role/`, {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ role, reason }),
      })
      if (!response.ok) throw new Error('Failed to update role')
      
      setUsers(users.map(u => u.id === userId ? { ...u, role } : u))
      setSelectedUser(null)
      setNewRole('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update role')
    }
  }

  return (
    <div className="space-y-6">
      {/* Search */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="relative">
          <Search className="absolute left-3 top-3 w-5 h-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search users..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
      </div>

      {error && <ErrorState title="Error" message={error} />}
      {loading ? (
        <LoadingState label="Loading users" />
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">User</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Email</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Role</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Bookings</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Status</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {users.map((user) => (
                  <tr key={user.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center">
                          <span className="text-sm font-semibold text-blue-600">
                            {user.username.charAt(0).toUpperCase()}
                          </span>
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">{user.username}</p>
                          <p className="text-xs text-gray-500">{user.first_name} {user.last_name}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-600">{user.email}</td>
                    <td className="px-6 py-4">
                      <RoleBadge role={user.role} />
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-900">{user.total_bookings}</td>
                    <td className="px-6 py-4">
                      <span
                        className={`px-3 py-1 rounded-full text-xs font-semibold ${
                          user.is_active
                            ? 'bg-green-100 text-green-800'
                            : 'bg-gray-100 text-gray-800'
                        }`}
                      >
                        {user.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <div className="relative">
                        <button
                          onClick={() => setSelectedUser(selectedUser === user.id ? null : user.id)}
                          className="px-3 py-1 bg-blue-100 text-blue-700 rounded-lg text-sm font-medium hover:bg-blue-200"
                        >
                          <ChevronDown className="w-4 h-4" />
                        </button>
                        {selectedUser === user.id && (
                          <RoleChangeMenu
                            currentRole={user.role}
                            onRoleSelect={(role) => {
                              setNewRole(role)
                              handleRoleChange(user.id, role)
                            }}
                          />
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

function RoleBadge({ role }: { role: string }) {
  const colors: Record<string, string> = {
    admin: 'bg-purple-100 text-purple-800',
    organizer: 'bg-blue-100 text-blue-800',
    staff: 'bg-green-100 text-green-800',
    customer: 'bg-gray-100 text-gray-800',
  }

  return (
    <span className={`px-3 py-1 rounded-full text-xs font-semibold ${colors[role] || colors.customer}`}>
      {role}
    </span>
  )
}

function RoleChangeMenu({
  currentRole,
  onRoleSelect,
}: {
  currentRole: string
  onRoleSelect: (role: string) => void
}) {
  const roles = ['admin', 'organizer', 'staff', 'customer']

  return (
    <div className="absolute right-0 mt-2 w-48 bg-white rounded-lg shadow-lg z-10 border border-gray-200">
      <div className="p-2">
        {roles.map((role) => (
          <button
            key={role}
            onClick={() => onRoleSelect(role)}
            disabled={role === currentRole}
            className={`w-full text-left px-4 py-2 rounded text-sm ${
              role === currentRole
                ? 'bg-blue-50 text-blue-900 font-semibold cursor-not-allowed'
                : 'hover:bg-gray-100'
            }`}
          >
            {role}
          </button>
        ))}
      </div>
    </div>
  )
}
