import { useEffect, useState } from 'react'
import { Check, X, Clock, AlertCircle, Building2, User } from 'lucide-react'
import { api } from '../../api'
import { ErrorState, LoadingState } from '../Feedback'
import type { OrganizerApplication } from '../../types'

export default function AdminOrganizerApplications() {
  const [applications, setApplications] = useState<OrganizerApplication[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [actionModal, setActionModal] = useState<{
    app: OrganizerApplication
    action: 'approve' | 'reject'
  } | null>(null)
  const [reviewNote, setReviewNote] = useState('')
  const [actionLoading, setActionLoading] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  useEffect(() => {
    fetchApplications()
  }, [statusFilter])

  const fetchApplications = async () => {
    try {
      setLoading(true)
      const params: Record<string, string> = {}
      if (statusFilter) params.status = statusFilter

      const { data } = await api.adminOrganizerApplications(params)
      setApplications(Array.isArray(data) ? data : (data as any).results || [])
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load applications')
    } finally {
      setLoading(false)
    }
  }

  const handleActionSubmit = async () => {
    if (!actionModal) return
    setActionError(null)

    if (actionModal.action === 'reject' && !reviewNote.trim()) {
      setActionError('Please provide a rejection note explaining why the application was declined.')
      return
    }

    try {
      setActionLoading(true)
      if (actionModal.action === 'approve') {
        await api.approveOrganizerApplication(actionModal.app.id, reviewNote)
      } else {
        await api.rejectOrganizerApplication(actionModal.app.id, reviewNote)
      }

      // Update state locally
      setApplications((prev) =>
        prev.map((item) =>
          item.id === actionModal.app.id
            ? {
                ...item,
                status: actionModal.action === 'approve' ? 'approved' : 'rejected',
                review_note: reviewNote,
              }
            : item,
        ),
      )

      setActionModal(null)
      setReviewNote('')
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Operation failed'
      setActionError(msg)
    } finally {
      setActionLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header and Filter */}
      <div className="bg-white rounded-lg shadow p-4 flex flex-col md:flex-row gap-4 items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-gray-900">Organizer Access Applications</h2>
          <p className="text-sm text-gray-500">
            Review and approve customer requests to organize events on TicketFlow.
          </p>
        </div>

        <div className="flex gap-2">
          {[
            { id: '', label: 'All' },
            { id: 'pending', label: 'Pending' },
            { id: 'approved', label: 'Approved' },
            { id: 'rejected', label: 'Rejected' },
          ].map((f) => (
            <button
              key={f.id}
              onClick={() => setStatusFilter(f.id)}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium ${
                statusFilter === f.id
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorState title="Error" message={error} />}

      {loading ? (
        <LoadingState label="Loading organizer applications" />
      ) : applications.length === 0 ? (
        <div className="bg-white rounded-lg shadow p-12 text-center text-gray-500">
          <Building2 className="w-12 h-12 text-gray-400 mx-auto mb-3" />
          <p className="text-base font-semibold text-gray-800">No applications found</p>
          <p className="text-sm text-gray-500 mt-1">
            {statusFilter
              ? `There are no ${statusFilter} organizer applications.`
              : 'No customers have applied for organizer permissions yet.'}
          </p>
        </div>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-700 uppercase">
                <tr>
                  <th className="px-6 py-3">Applicant</th>
                  <th className="px-6 py-3">Organization</th>
                  <th className="px-6 py-3">Contact</th>
                  <th className="px-6 py-3">Description</th>
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Submitted</th>
                  <th className="px-6 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200 text-sm">
                {applications.map((app) => (
                  <tr key={app.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4">
                      <div className="font-semibold text-gray-900">{app.username}</div>
                      <div className="text-xs text-gray-500">{app.user_email}</div>
                    </td>
                    <td className="px-6 py-4">
                      <div className="font-medium text-gray-800">{app.organization_name}</div>
                    </td>
                    <td className="px-6 py-4 text-gray-600">
                      {app.phone || '—'}
                    </td>
                    <td className="px-6 py-4 text-gray-600 max-w-xs truncate" title={app.description}>
                      {app.description || '—'}
                    </td>
                    <td className="px-6 py-4">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                          app.status === 'approved'
                            ? 'bg-green-100 text-green-800'
                            : app.status === 'rejected'
                            ? 'bg-red-100 text-red-800'
                            : 'bg-yellow-100 text-yellow-800'
                        }`}
                      >
                        {app.status === 'pending' && <Clock className="w-3 h-3 mr-1" />}
                        {app.status === 'approved' && <Check className="w-3 h-3 mr-1" />}
                        {app.status === 'rejected' && <X className="w-3 h-3 mr-1" />}
                        {app.status.charAt(0).toUpperCase() + app.status.slice(1)}
                      </span>
                      {app.review_note && (
                        <div className="text-xs text-gray-500 mt-1 truncate max-w-xs" title={app.review_note}>
                          Note: {app.review_note}
                        </div>
                      )}
                    </td>
                    <td className="px-6 py-4 text-xs text-gray-500 whitespace-nowrap">
                      {new Date(app.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-6 py-4 text-right whitespace-nowrap">
                      {app.status === 'pending' ? (
                        <div className="inline-flex gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              setActionModal({ app, action: 'approve' })
                              setReviewNote('')
                              setActionError(null)
                            }}
                            className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-white bg-green-600 rounded-md hover:bg-green-700 transition-colors"
                          >
                            <Check className="w-3.5 h-3.5" /> Approve
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setActionModal({ app, action: 'reject' })
                              setReviewNote('')
                              setActionError(null)
                            }}
                            className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-white bg-red-600 rounded-md hover:bg-red-700 transition-colors"
                          >
                            <X className="w-3.5 h-3.5" /> Reject
                          </button>
                        </div>
                      ) : (
                        <span className="text-xs text-gray-400">Reviewed</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Review Modal */}
      {actionModal && (
        <div className="fixed inset-0 z-50 bg-black bg-opacity-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-md w-full p-6 space-y-4">
            <h3 className="text-lg font-bold text-gray-900">
              {actionModal.action === 'approve'
                ? `Approve Organizer Access`
                : `Reject Organizer Application`}
            </h3>
            <p className="text-sm text-gray-600">
              {actionModal.action === 'approve'
                ? `Approving this application will promote user "${actionModal.app.username}" to the ORGANIZER role and create their official Organizer profile.`
                : `Rejecting this application will keep "${actionModal.app.username}" as a CUSTOMER. Please provide a reason below.`}
            </p>

            {actionError && (
              <div className="p-3 bg-red-50 border border-red-200 rounded text-sm text-red-700">
                {actionError}
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-gray-700 mb-1">
                {actionModal.action === 'approve'
                  ? 'Approval Note (Optional)'
                  : 'Rejection Reason (Required)'}
              </label>
              <textarea
                rows={3}
                required={actionModal.action === 'reject'}
                value={reviewNote}
                onChange={(e) => setReviewNote(e.target.value)}
                placeholder={
                  actionModal.action === 'approve'
                    ? 'e.g. Credentials and past events verified.'
                    : 'e.g. Incomplete details or unverifiable contact number.'
                }
                className="w-full p-2 border border-gray-300 rounded text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                disabled={actionLoading}
                onClick={() => setActionModal(null)}
                className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={actionLoading}
                onClick={handleActionSubmit}
                className={`px-4 py-2 text-sm font-semibold text-white rounded-lg transition-colors ${
                  actionModal.action === 'approve'
                    ? 'bg-green-600 hover:bg-green-700'
                    : 'bg-red-600 hover:bg-red-700'
                }`}
              >
                {actionLoading
                  ? 'Processing…'
                  : actionModal.action === 'approve'
                  ? 'Confirm Approval'
                  : 'Confirm Rejection'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
