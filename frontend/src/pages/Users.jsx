import { useState, useEffect } from 'react'
import { UserCog, Search, Edit3, Key, Power, Trash2, Plus, X } from 'lucide-react'
import { api } from '../utils/api'

const roleLabels = {
  admin: '管理员',
  leader: '部门负责人',
  employee: '普通员工',
}

const roleOptions = [
  { value: '', label: '全部角色' },
  { value: 'admin', label: '管理员' },
  { value: 'leader', label: '部门负责人' },
  { value: 'employee', label: '普通员工' },
]

export default function Users() {
  const [search, setSearch] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [deptFilter, setDeptFilter] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)

  const [showCreateModal, setShowCreateModal] = useState(false)
  const [showEditModal, setShowEditModal] = useState(false)
  const [showResetModal, setShowResetModal] = useState(false)
  const [currentUser, setCurrentUser] = useState(null)

  const [createForm, setCreateForm] = useState({
    username: '',
    password: '',
    full_name: '',
    role: 'employee',
    dept_lv2: '',
  })
  const [editForm, setEditForm] = useState({
    full_name: '',
    role: 'employee',
    dept_lv2: '',
    is_active: true,
  })
  const [resetForm, setResetForm] = useState({
    new_password: '',
    confirm_password: '',
  })

  const fetchData = async () => {
    setLoading(true)
    try {
      const params = {
        page: 1,
        page_size: 100,
      }
      if (search) params.search = search
      if (roleFilter) params.role = roleFilter
      if (deptFilter) params.dept = deptFilter
      const result = await api.getAdminUsers(params)
      setData(result)
    } catch (err) {
      console.error('获取用户列表失败:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [search, roleFilter, deptFilter])

  const handleSearch = () => {
    setSearch(searchInput.trim())
  }

  const handleSearchKeyDown = (e) => {
    if (e.key === 'Enter') handleSearch()
  }

  const deptList = data?.items
    ? [...new Set(data.items.map(u => u.dept_lv2).filter(Boolean))]
    : []

  const formatDate = (dateStr) => {
    if (!dateStr) return '-'
    const d = new Date(dateStr)
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
  }

  const handleCreateSubmit = async () => {
    if (!createForm.username || !createForm.password || !createForm.full_name) {
      alert('请填写用户名、密码和姓名')
      return
    }
    if (createForm.password.length < 6) {
      alert('密码长度至少 6 位')
      return
    }
    try {
      await api.createAdminUser(createForm)
      setShowCreateModal(false)
      setCreateForm({
        username: '',
        password: '',
        full_name: '',
        role: 'employee',
        dept_lv2: '',
      })
      fetchData()
    } catch (err) {
      alert('创建失败: ' + err.message)
    }
  }

  const openEditModal = (user) => {
    setCurrentUser(user)
    setEditForm({
      full_name: user.full_name || '',
      role: user.role,
      dept_lv2: user.dept_lv2 || '',
      is_active: user.is_active,
    })
    setShowEditModal(true)
  }

  const handleEditSubmit = async () => {
    if (!currentUser) return
    try {
      await api.updateAdminUser(currentUser.id, editForm)
      setShowEditModal(false)
      setCurrentUser(null)
      fetchData()
    } catch (err) {
      alert('更新失败: ' + err.message)
    }
  }

  const openResetModal = (user) => {
    setCurrentUser(user)
    setResetForm({ new_password: '', confirm_password: '' })
    setShowResetModal(true)
  }

  const handleResetSubmit = async () => {
    if (!currentUser) return
    if (resetForm.new_password.length < 6) {
      alert('新密码长度至少 6 位')
      return
    }
    if (resetForm.new_password !== resetForm.confirm_password) {
      alert('两次输入的密码不一致')
      return
    }
    try {
      await api.resetAdminUserPassword(currentUser.id, resetForm.new_password)
      setShowResetModal(false)
      setCurrentUser(null)
      alert('密码重置成功')
    } catch (err) {
      alert('重置失败: ' + err.message)
    }
  }

  const handleToggleActive = async (user) => {
    const action = user.is_active ? '禁用' : '启用'
    if (!confirm(`确定要${action}用户「${user.username}」吗？`)) return
    try {
      await api.updateAdminUser(user.id, { is_active: !user.is_active })
      fetchData()
    } catch (err) {
      alert('操作失败: ' + err.message)
    }
  }

  const handleDelete = async (user) => {
    if (!confirm(`确定要删除用户「${user.username}」吗？该操作将禁用用户账户。`)) return
    try {
      await api.deleteAdminUser(user.id)
      fetchData()
    } catch (err) {
      alert('删除失败: ' + err.message)
    }
  }

  const items = data?.items || []
  const total = data?.total || 0

  return (
    <div className="flex flex-col h-full">
      {/* 顶部栏 */}
      <div className="h-16 border-b border-gray-200 bg-white px-6 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-800">用户管理</h1>
          <p className="text-sm text-gray-500">管理系统用户账户和权限</p>
        </div>
        <button
          onClick={() => setShowCreateModal(true)}
          className="flex items-center gap-2 px-4 py-2 bg-primary-600 text-white text-sm rounded-lg hover:bg-primary-700 transition-colors shadow-sm"
        >
          <Plus size={16} />
          新增用户
        </button>
      </div>

      {/* 筛选栏 */}
      <div className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center gap-4 flex-wrap">
          <div className="flex items-center gap-2 flex-1 max-w-xs">
            <Search size={16} className="text-gray-400" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onKeyDown={handleSearchKeyDown}
              placeholder="搜索用户名或姓名..."
              className="flex-1 px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
            />
            <button
              onClick={handleSearch}
              className="px-3 py-1.5 text-sm bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors"
            >
              搜索
            </button>
          </div>

          <select
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
          >
            {roleOptions.map(opt => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>

          <select
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
          >
            <option value="">全部部门</option>
            {deptList.map(d => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>

          <span className="text-sm text-gray-500">共 {total} 个用户</span>
        </div>
      </div>

      {/* 内容区 */}
      <div className="flex-1 overflow-auto p-6">
        {loading ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-gray-500">加载中...</div>
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">用户名</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">姓名</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">角色</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">部门</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">状态</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600">创建时间</th>
                    <th className="px-5 py-3 text-left text-sm font-medium text-gray-600 w-48">操作</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {items.map((user) => (
                    <tr key={user.id} className="hover:bg-gray-50">
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center text-primary-600 text-sm font-medium">
                            {user.username?.[0]?.toUpperCase() || '?'}
                          </div>
                          <span className="text-sm font-medium text-gray-800">{user.username}</span>
                        </div>
                      </td>
                      <td className="px-5 py-3 text-sm text-gray-700">{user.full_name || '-'}</td>
                      <td className="px-5 py-3 text-sm text-gray-700">{roleLabels[user.role] || user.role}</td>
                      <td className="px-5 py-3 text-sm text-gray-600">{user.dept_lv2 || '-'}</td>
                      <td className="px-5 py-3">
                        <span className={`inline-flex px-2 py-0.5 text-xs rounded-full ${
                          user.is_active
                            ? 'bg-green-100 text-green-700'
                            : 'bg-gray-100 text-gray-600'
                        }`}>
                          {user.is_active ? '启用' : '禁用'}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-sm text-gray-500">{formatDate(user.created_at)}</td>
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-1">
                          <button
                            onClick={() => openEditModal(user)}
                            className="p-1.5 text-gray-400 hover:text-primary-600 hover:bg-primary-50 rounded-lg transition-colors"
                            title="编辑"
                          >
                            <Edit3 size={14} />
                          </button>
                          <button
                            onClick={() => openResetModal(user)}
                            className="p-1.5 text-gray-400 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
                            title="重置密码"
                          >
                            <Key size={14} />
                          </button>
                          <button
                            onClick={() => handleToggleActive(user)}
                            className={`p-1.5 rounded-lg transition-colors ${
                              user.is_active
                                ? 'text-gray-400 hover:text-orange-600 hover:bg-orange-50'
                                : 'text-green-500 hover:text-green-700 hover:bg-green-50'
                            }`}
                            title={user.is_active ? '禁用' : '启用'}
                          >
                            <Power size={14} />
                          </button>
                          <button
                            onClick={() => handleDelete(user)}
                            className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                            title="删除"
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {items.length === 0 && (
                    <tr>
                      <td colSpan={7} className="px-5 py-12 text-center text-gray-400">
                        暂无用户数据
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* 新增用户弹窗 */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md">
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100">
              <h2 className="text-base font-semibold text-gray-800">新增用户</h2>
              <button
                onClick={() => setShowCreateModal(false)}
                className="p-1 text-gray-400 hover:text-gray-600 rounded"
              >
                <X size={18} />
              </button>
            </div>
            <div className="p-6 space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">用户名 *</label>
                <input
                  type="text"
                  value={createForm.username}
                  onChange={(e) => setCreateForm({ ...createForm, username: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                  placeholder="至少3个字符"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">密码 *</label>
                <input
                  type="password"
                  value={createForm.password}
                  onChange={(e) => setCreateForm({ ...createForm, password: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                  placeholder="至少6个字符"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">姓名 *</label>
                <input
                  type="text"
                  value={createForm.full_name}
                  onChange={(e) => setCreateForm({ ...createForm, full_name: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">角色</label>
                <select
                  value={createForm.role}
                  onChange={(e) => setCreateForm({ ...createForm, role: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                >
                  <option value="employee">普通员工</option>
                  <option value="leader">部门负责人</option>
                  <option value="admin">管理员</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">部门</label>
                <input
                  type="text"
                  value={createForm.dept_lv2}
                  onChange={(e) => setCreateForm({ ...createForm, dept_lv2: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                  placeholder="如：后端开发部"
                />
              </div>
            </div>
            <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-gray-100">
              <button
                onClick={() => setShowCreateModal(false)}
                className="px-4 py-2 text-sm text-gray-600 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
              >
                取消
              </button>
              <button
                onClick={handleCreateSubmit}
                className="px-4 py-2 text-sm text-white bg-primary-600 rounded-lg hover:bg-primary-700 transition-colors"
              >
                确定创建
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 编辑用户弹窗 */}
      {showEditModal && currentUser && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md">
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100">
              <h2 className="text-base font-semibold text-gray-800">
                编辑用户 - {currentUser.username}
              </h2>
              <button
                onClick={() => { setShowEditModal(false); setCurrentUser(null) }}
                className="p-1 text-gray-400 hover:text-gray-600 rounded"
              >
                <X size={18} />
              </button>
            </div>
            <div className="p-6 space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">姓名</label>
                <input
                  type="text"
                  value={editForm.full_name}
                  onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">角色</label>
                <select
                  value={editForm.role}
                  onChange={(e) => setEditForm({ ...editForm, role: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                >
                  <option value="employee">普通员工</option>
                  <option value="leader">部门负责人</option>
                  <option value="admin">管理员</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">部门</label>
                <input
                  type="text"
                  value={editForm.dept_lv2}
                  onChange={(e) => setEditForm({ ...editForm, dept_lv2: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                />
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="checkbox"
                  id="is_active_edit"
                  checked={editForm.is_active}
                  onChange={(e) => setEditForm({ ...editForm, is_active: e.target.checked })}
                  className="w-4 h-4 rounded border-gray-300 text-primary-600 focus:ring-primary-500"
                />
                <label htmlFor="is_active_edit" className="text-sm text-gray-700">账户启用</label>
              </div>
            </div>
            <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-gray-100">
              <button
                onClick={() => { setShowEditModal(false); setCurrentUser(null) }}
                className="px-4 py-2 text-sm text-gray-600 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
              >
                取消
              </button>
              <button
                onClick={handleEditSubmit}
                className="px-4 py-2 text-sm text-white bg-primary-600 rounded-lg hover:bg-primary-700 transition-colors"
              >
                保存修改
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 重置密码弹窗 */}
      {showResetModal && currentUser && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md">
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100">
              <h2 className="text-base font-semibold text-gray-800">
                重置密码 - {currentUser.username}
              </h2>
              <button
                onClick={() => { setShowResetModal(false); setCurrentUser(null) }}
                className="p-1 text-gray-400 hover:text-gray-600 rounded"
              >
                <X size={18} />
              </button>
            </div>
            <div className="p-6 space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">新密码 *</label>
                <input
                  type="password"
                  value={resetForm.new_password}
                  onChange={(e) => setResetForm({ ...resetForm, new_password: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                  placeholder="至少6个字符"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">确认新密码 *</label>
                <input
                  type="password"
                  value={resetForm.confirm_password}
                  onChange={(e) => setResetForm({ ...resetForm, confirm_password: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
                  placeholder="再次输入新密码"
                />
              </div>
            </div>
            <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-gray-100">
              <button
                onClick={() => { setShowResetModal(false); setCurrentUser(null) }}
                className="px-4 py-2 text-sm text-gray-600 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
              >
                取消
              </button>
              <button
                onClick={handleResetSubmit}
                className="px-4 py-2 text-sm text-white bg-primary-600 rounded-lg hover:bg-primary-700 transition-colors"
              >
                确认重置
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
