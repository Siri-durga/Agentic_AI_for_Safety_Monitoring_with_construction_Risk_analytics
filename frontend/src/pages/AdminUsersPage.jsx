import React, { useState, useEffect } from 'react';
import { Users, Shield, CheckCircle2, XCircle } from 'lucide-react';
import { authApi } from '../api/client';

const AdminUsersPage = () => {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');

  const fetchUsers = async () => {
    try {
      const res = await authApi.listUsers();
      setUsers(res.data || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Admin access required to manage users.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, []);

  const handleRoleUpdate = async (userId, role, isActive) => {
    try {
      await authApi.updateUserRole(userId, { role, is_active: isActive });
      await fetchUsers();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to update user role.');
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto animate-fadeIn">
      <div>
        <h1 className="text-2xl font-black text-slate-900 flex items-center gap-2">
          <Users className="w-6 h-6 text-blue-600" />
          <span>Role-Based Access Control (Admin)</span>
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          Manage user roles across Admin, Safety Officer, Project Manager, and Viewer permissions.
        </p>
      </div>

      {errorMsg && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">{errorMsg}</div>
      )}

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="py-12 text-center text-xs text-slate-500">Loading users...</div>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase font-bold border-b border-slate-200">
              <tr>
                <th className="py-3.5 px-6">Name</th>
                <th className="py-3.5 px-6">Email</th>
                <th className="py-3.5 px-6">Role</th>
                <th className="py-3.5 px-6">Status</th>
                <th className="py-3.5 px-6 text-right">Toggle Active</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50/70">
                  <td className="py-3.5 px-6 font-bold text-slate-900">{u.name}</td>
                  <td className="py-3.5 px-6 text-slate-600">{u.email}</td>
                  <td className="py-3.5 px-6">
                    <select
                      value={u.role}
                      onChange={(e) => handleRoleUpdate(u.id, e.target.value, u.is_active)}
                      className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1 text-xs font-bold text-slate-800"
                    >
                      <option value="Admin">Admin</option>
                      <option value="Safety Officer">Safety Officer</option>
                      <option value="Project Manager">Project Manager</option>
                      <option value="Viewer">Viewer</option>
                    </select>
                  </td>
                  <td className="py-3.5 px-6">
                    {u.is_active ? (
                      <span className="inline-flex items-center gap-1 text-emerald-700 font-bold">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Active
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-red-600 font-bold">
                        <XCircle className="w-3.5 h-3.5" /> Disabled
                      </span>
                    )}
                  </td>
                  <td className="py-3.5 px-6 text-right">
                    <button
                      onClick={() => handleRoleUpdate(u.id, u.role, !u.is_active)}
                      className="px-3 py-1 rounded-lg border border-slate-200 hover:bg-slate-100 text-xs font-semibold"
                    >
                      {u.is_active ? 'Deactivate' : 'Activate'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};

export default AdminUsersPage;
