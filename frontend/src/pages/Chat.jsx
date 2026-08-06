import { useState, useRef, useEffect } from 'react'
import { Send, Bot, User, Loader2, Wrench, AlertCircle, Brain, CheckCircle2, XCircle, Plus, ChevronDown, ChevronRight, Sparkles, Download, FileText, ThumbsUp, ThumbsDown, X } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useNavigate } from 'react-router-dom'
import { api } from '../utils/api'
import { useAuth } from '../context/AuthContext'

const API_BASE = ''

export default function Chat() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [conversationId, setConversationId] = useState(null)
  const [conversations, setConversations] = useState([])
  const [conversationsLoading, setConversationsLoading] = useState(true)
  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)
  // 把 EventSource 替换成 AbortController：统一取消 SSE fetch
  const abortRef = useRef(null)
  const streamEndedRef = useRef(false)
  const retryCountRef = useRef(0)
  const retryTimerRef = useRef(null)

  const pad2 = (n) => String(n).padStart(2, '0')
  const today = new Date()
  const yyyy = today.getFullYear()
  const mm = today.getMonth()
  const currentMonthStart = `${yyyy}-${pad2(mm + 1)}-01`
  const currentMonthEnd = new Date(yyyy, mm + 1, 0)
  const currentMonthEndStr = `${yyyy}-${pad2(mm + 1)}-${pad2(currentMonthEnd.getDate())}`

  const suggestions = [
    {
      label: '查看本月各部门工时分布',
      text: `查看本月各部门工时分布，时间段从 ${currentMonthStart} 到 ${currentMonthEndStr}，视图按部门汇总（query_worklogs: view_type=summary, period_start=${currentMonthStart}, period_end=${currentMonthEndStr}）。`
    },
    { label: '查询后端开发部有多少人', text: '查询后端开发部有多少人，按部门筛选后端开发部，视图类型为统计(count)（query_employees: dept=后端开发部, view_type=count）。' },
    { label: '统计进行中的任务数量', text: '统计进行中的任务数量，筛选状态为进行中，视图类型为统计(count)（query_tasks: status=进行中, view_type=count）。' },
    { label: '查看全公司人员名单', text: '查看全公司人员名单，视图类型为列表(list)（query_employees: view_type=list）。' }
  ]

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  useEffect(() => {
    return () => {
      clearTimeout(retryTimerRef.current)
      retryTimerRef.current = null
      if (abortRef.current) {
        try { abortRef.current.abort() } catch (e) { /* noop */ }
        abortRef.current = null
      }
    }
  }, [])

  const fetchConversations = async () => {
    try {
      const data = await api.getConversations()
      setConversations(data || [])
    } catch (err) {
      console.error('获取会话列表失败:', err)
    } finally {
      setConversationsLoading(false)
    }
  }

  // 反馈相关
  const [feedbackState, setFeedbackState] = useState({})  // { [msgId]: 'thumbs_up' | 'thumbs_down' }
  const [feedbackPanelMsgId, setFeedbackPanelMsgId] = useState(null)
  const [feedbackCategory, setFeedbackCategory] = useState('')
  const [feedbackComment, setFeedbackComment] = useState('')
  const [feedbackSubmitting, setFeedbackSubmitting] = useState(false)

  const feedbackCategories = [
    { value: 'answer_wrong', label: '回答错误' },
    { value: 'hallucination', label: '内容幻觉' },
    { value: 'irrelevant', label: '答非所问' },
    { value: 'too_slow', label: '响应太慢' },
    { value: 'other', label: '其他问题' },
  ]

  const handleQuickFeedback = async (msg, rating) => {
    const currentRating = feedbackState[msg.id]
    if (currentRating === rating) {
      // 取消反馈
      setFeedbackState(prev => {
        const next = { ...prev }
        delete next[msg.id]
        return next
      })
      return
    }

    if (rating === 'thumbs_up') {
      // 点赞直接提交
      try {
        setFeedbackSubmitting(true)
        await api.submitFeedback({
          rating,
          message_id: typeof msg.id === 'number' ? msg.id : null,
          conversation_id: null,
        })
        setFeedbackState(prev => ({ ...prev, [msg.id]: rating }))
      } catch (err) {
        console.error('提交反馈失败:', err)
      } finally {
        setFeedbackSubmitting(false)
      }
    } else {
      // 点踩打开反馈面板
      setFeedbackPanelMsgId(msg.id)
      setFeedbackCategory('')
      setFeedbackComment('')
    }
  }

  const submitNegativeFeedback = async () => {
    if (!feedbackPanelMsgId) return
    try {
      setFeedbackSubmitting(true)
      const msg = messages.find(m => m.id === feedbackPanelMsgId)
      await api.submitFeedback({
        rating: 'thumbs_down',
        message_id: typeof feedbackPanelMsgId === 'number' ? feedbackPanelMsgId : null,
        conversation_id: null,
        category: feedbackCategory || undefined,
        comment: feedbackComment.trim() || undefined,
      })
      setFeedbackState(prev => ({ ...prev, [feedbackPanelMsgId]: 'thumbs_down' }))
      setFeedbackPanelMsgId(null)
    } catch (err) {
      console.error('提交反馈失败:', err)
    } finally {
      setFeedbackSubmitting(false)
    }
  }

  useEffect(() => {
    fetchConversations()
  }, [])

  useEffect(() => {
    const handleNewChat = () => startNewChat()
    const handleSelect = (e) => handleSelectConversation(e.detail.sessionId)
    const handleDeleted = (e) => {
      setConversations((prev) => prev.filter((c) => c.session_id !== e.detail.sessionId))
      if (e.detail.sessionId === conversationId) startNewChat()
    }
    const handleRenamed = (e) => {
      setConversations((prev) =>
        prev.map((c) => c.session_id === e.detail.sessionId ? { ...c, title: e.detail.title } : c)
      )
    }
    window.addEventListener('new-chat-requested', handleNewChat)
    window.addEventListener('select-conversation-requested', handleSelect)
    window.addEventListener('conversation-deleted', handleDeleted)
    window.addEventListener('conversation-renamed', handleRenamed)
    return () => {
      window.removeEventListener('new-chat-requested', handleNewChat)
      window.removeEventListener('select-conversation-requested', handleSelect)
      window.removeEventListener('conversation-deleted', handleDeleted)
      window.removeEventListener('conversation-renamed', handleRenamed)
    }
  }, [conversationId])

  const handleSelectConversation = async (sessionId) => {
    if (sessionId === conversationId) return
    if (abortRef.current) {
      try { abortRef.current.abort() } catch (e) { /* noop */ }
      abortRef.current = null
    }
    setLoading(false)
    setError('')
    try {
      const msgs = await api.getConversationMessages(sessionId)
      const formattedMessages = msgs
        .filter((m) => m.role === 'user' || m.role === 'assistant')
        .map((m) => {
          const steps = []
          if (m.role === 'assistant' && m.thinking) {
            steps.push({
              id: `step-history-${m.id}`,
              type: 'thinking',
              status: 'done',
              content: m.thinking,
            })
          }
          if (m.role === 'assistant' && m.tool_calls && m.tool_calls.length > 0) {
            m.tool_calls.forEach((tc, idx) => {
              steps.push({
                id: `tool-history-${m.id}-${idx}`,
                type: 'tool_call',
                tool: tc.name,
                toolDisplay: tc.name,
                params: tc.arguments,
                status: 'done',
              })
            })
          }
          return {
            id: m.id,
            role: m.role,
            content: m.content,
            thought: m.thinking || '',
            steps,
            isStreaming: false,
            isThinking: false,
          }
        })
      setMessages(formattedMessages)
      setConversationId(sessionId)
      setInput('')
    } catch (err) {
      console.error('加载会话消息失败:', err)
      setError('加载会话失败，请重试')
    }
  }

  const handleDeleteConversation = async (sessionId) => {
    try {
      await api.deleteConversation(sessionId)
      setConversations((prev) => prev.filter((c) => c.session_id !== sessionId))
      if (sessionId === conversationId) {
        startNewChat()
      }
    } catch (err) {
      console.error('删除会话失败:', err)
      setError('删除会话失败，请重试')
    }
  }

  const handleRenameConversation = async (sessionId, newTitle) => {
    try {
      await api.renameConversation(sessionId, newTitle)
      setConversations((prev) =>
        prev.map((c) =>
          c.session_id === sessionId ? { ...c, title: newTitle } : c
        )
      )
    } catch (err) {
      console.error('重命名会话失败:', err)
      setError('重命名会话失败，请重试')
    }
  }

  const startNewChat = () => {
    if (abortRef.current) {
      try { abortRef.current.abort() } catch (e) { /* noop */ }
      abortRef.current = null
    }
    setMessages([])
    setConversationId(null)
    setError('')
    setLoading(false)
    inputRef.current?.focus()
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    if (!input.trim() || loading) return

    const userMessage = input.trim()
    setInput('')
    setLoading(true)
    setError('')
    streamEndedRef.current = false
    retryCountRef.current = 0
    clearTimeout(retryTimerRef.current)
    retryTimerRef.current = null

    // 取消上一次 SSE（如果还活着）
    if (abortRef.current) {
      try { abortRef.current.abort() } catch (_) { /* noop */ }
      abortRef.current = null
    }

    setMessages(prev => [...prev, { role: 'user', content: userMessage }])

    const assistantMsgId = Date.now()
    setMessages(prev => [...prev, {
      id: assistantMsgId,
      role: 'assistant',
      content: '',
      thought: '',
      steps: [],
      isStreaming: true,
      isThinking: true
    }])

    // 标记 loading/stream 结束，并把 assistant 卡片流式态关闭
    const markStreamEnded = () => {
      streamEndedRef.current = true
      retryCountRef.current = 0
      clearTimeout(retryTimerRef.current)
      retryTimerRef.current = null
      abortRef.current = null
      setLoading(false)
      setMessages(prev => prev.map(m =>
        m.id === assistantMsgId ? { ...m, isStreaming: false, isThinking: false } : m
      ))
      inputRef.current?.focus()
    }

    const handleAuthFail = () => {
      try { logout() } catch (_) { /* noop */ }
      localStorage.removeItem('token')
      setError('登录状态失效，请重新登录')
      markStreamEnded()
      try { navigate('/login', { replace: true }) } catch (_) { /* noop */ }
    }

    // 运行 SSE：POST /api/chat/stream，body JSON，token 走 Authorization Header（URL 不带明文）
    const runSseOnce = async () => {
      const controller = new AbortController()
      abortRef.current = controller

      const token = localStorage.getItem('token') || ''
      let response
      try {
        response = await fetch(`${API_BASE}/api/chat/stream`, {
          method: 'POST',
          signal: controller.signal,
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'text/event-stream',
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          body: JSON.stringify({
            message: userMessage,
            conversation_id: conversationId || null,
          }),
        })
      } catch (networkErr) {
        // 纯 fetch() 层失败：只有这个算「连接断开，网络不可达」
        if (controller.signal.aborted) return
        if (retryCountRef.current < 3) {
          const delay = Math.pow(2, retryCountRef.current) * 1000
          retryCountRef.current += 1
          retryTimerRef.current = setTimeout(() => {
            runSseOnce().catch(err => console.error('SSE retry failed:', err))
          }, delay)
          return
        }
        retryCountRef.current = 0
        setMessages(prev => prev.map(m =>
          m.id === assistantMsgId
            ? { ...m, content: `连接出错: ${networkErr?.message || '网络连接失败'}`, isStreaming: false, isThinking: false }
            : m
        ))
        setError('连接断开，请重试')
        markStreamEnded()
        return
      }

      // HTTP/非 2xx: 按状态分级，只有 network 错才算「连接断开」
      if (!response.ok) {
        if (response.status === 401) { handleAuthFail(); return }
        let detailText = 'Request failed'
        try {
          const errData = await response.json().catch(() => null)
          if (errData && errData.detail) detailText = String(errData.detail)
          else detailText = await response.text() || detailText
        } catch (_) { /* ignore */ }
        const tag = response.status >= 500 ? '后端异常' : response.status >= 400 ? '请求错误' : '服务异常'
        setMessages(prev => prev.map(m =>
          m.id === assistantMsgId
            ? { ...m, content: `${tag}(${response.status}): ${detailText}`, isStreaming: false, isThinking: false }
            : m
        ))
        setError(`${tag}(${response.status}): ${detailText}`)
        markStreamEnded()
        return
      }

      // 解析 SSE 字节流：ReadableStream 逐行，找 data: {...} 帧
      const reader = response.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''
      let authHandled = false

      try {
        while (true) {
          const { value, done } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })

          // 逐帧切：SSE 帧之间是空行（\n\n 或 \r\n\r\n）
          let idx
          while ((idx = buffer.indexOf('\n\n')) >= 0 || (idx = buffer.indexOf('\r\n\r\n')) >= 0) {
            const rawFrame = buffer.slice(0, idx)
            buffer = buffer.slice(idx + (buffer[idx] === '\r' ? 4 : 2))

            // 提取所有 data: 行，拼接成一个完整 JSON
            const dataLines = []
            rawFrame.split(/\r?\n/).forEach(line => {
              const trimmed = line.trimStart()
              if (trimmed.startsWith('data:')) {
                dataLines.push(trimmed.slice(5).replace(/^ /, ''))
              }
            })
            if (dataLines.length === 0) continue
            const dataStr = dataLines.join('\n')
            if (dataStr === '') continue

            let event
            try { event = JSON.parse(dataStr) } catch (parseErr) {
              console.error('SSE parse error:', parseErr, 'raw:', dataStr)
              continue
            }

            // 错误分级：优先看 SSE 事件里是否自带 error_type
            if (event.type === 'error') {
              const et = String(event.error_type || event.errorType || '').toLowerCase()
              const msg = String(event.message || event.error || '未知错误')
              if (et === 'auth' && !authHandled) { authHandled = true; handleAuthFail(); return }
              if (et === 'param')    { setError(`参数错误：${msg}`) }
              else if (et === 'internal') { setError(`后端异常：${msg}`) }
              else if (response.status === 200 && et === '') { /* fallback 通用 */ }
              // 交给统一渲染：在消息卡片里显示错误
              handleStreamEvent(assistantMsgId, event)
              markStreamEnded()
              return
            }

            handleStreamEvent(assistantMsgId, event)
            if (event.type === 'done') {
              markStreamEnded()
              try { await reader.cancel() } catch (_) { /* noop */ }
              return
            }
          }
        }
        // 正常读到流 EOF：若从未收到 done，当作完成
        if (!streamEndedRef.current) {
          markStreamEnded()
        }
      } catch (readErr) {
        if (controller.signal.aborted) return
        console.error('SSE read error:', readErr)
        // 读阶段抛的错：走重试逻辑，但最多 3 次，超过显示后端异常详情
        if (retryCountRef.current < 3) {
          const delay = Math.pow(2, retryCountRef.current) * 1000
          retryCountRef.current += 1
          retryTimerRef.current = setTimeout(() => {
            runSseOnce().catch(err => console.error('SSE read retry failed:', err))
          }, delay)
          return
        }
        setMessages(prev => prev.map(m =>
          m.id === assistantMsgId
            ? { ...m, content: `后端异常：${readErr?.message || '读取中断'}`, isStreaming: false, isThinking: false }
            : m
        ))
        setError(`后端异常：${readErr?.message || '读取中断'}`)
        markStreamEnded()
      }
    }

    runSseOnce().catch(err => {
      console.error('Chat runSseOnce top-level error:', err)
      setMessages(prev => prev.map(m =>
        m.id === assistantMsgId
          ? { ...m, content: `连接出错: ${err?.message || err}`, isStreaming: false, isThinking: false }
          : m
      ))
      setError(err?.message || '连接失败')
      markStreamEnded()
    })
  }

  const handleStreamEvent = (msgId, event) => {
    setMessages(prev => prev.map(m => {
      if (m.id !== msgId) return m

      switch (event.type) {
        case 'conversation_id':
          setConversationId(event.conversation_id)
          fetchConversations()
          return m

        case 'thinking':
          return {
            ...m,
            isThinking: true,
            steps: [...m.steps, {
              id: `step-${event.step}`,
              type: 'thinking',
              step: event.step,
              status: 'running',
              content: '思考中...'
            }]
          }

        case 'thought':
          return { ...m, thought: event.content }

        case 'thought_final': {
          // 最后一轮思考完成，标记所有thinking为done
          const newSteps = [...m.steps]
          const lastThinkingIdx = newSteps.map(s => s.type).lastIndexOf('thinking')
          if (lastThinkingIdx >= 0 && newSteps[lastThinkingIdx].status === 'running') {
            newSteps[lastThinkingIdx] = {
              ...newSteps[lastThinkingIdx],
              status: 'done',
              content: event.content
            }
          }
          return { ...m, steps: newSteps, isThinking: false }
        }

        case 'content':
          return { ...m, content: m.content + event.content, isThinking: false }

        case 'tool_call': {
          const newSteps = [...m.steps]
          // 更新最后一个thinking步骤为完成，填入思考内容
          const lastThinkingIdx = newSteps.map(s => s.type).lastIndexOf('thinking')
          if (lastThinkingIdx >= 0) {
            newSteps[lastThinkingIdx] = {
              ...newSteps[lastThinkingIdx],
              status: 'done',
              content: m.thought || '已分析问题，准备调用工具'
            }
          }
          // 添加tool_call步骤
          newSteps.push({
            id: `tool-${event.tool_call_id}`,
            type: 'tool_call',
            tool: event.tool,
            toolDisplay: event.tool_display || event.tool,
            params: event.params,
            status: 'running'
          })
          return { ...m, steps: newSteps }
        }

        case 'tool_result': {
          const newSteps = [...m.steps]
          // 找到对应的tool_call并更新
          const toolIdx = newSteps.findIndex(
            s => s.type === 'tool_call' && s.tool === event.tool && s.status === 'running'
          )
          if (toolIdx >= 0) {
            newSteps[toolIdx] = {
              ...newSteps[toolIdx],
              status: event.status === 'ok' ? 'done' : 'error',
              result: event.result,
              summary: event.summary
            }
          }
          return { ...m, steps: newSteps }
        }

        case 'error':
          return { ...m, content: `处理出错: ${event.message || '未知错误'}`, isStreaming: false, isThinking: false }

        case 'done':
          fetchConversations()
          return { ...m, isStreaming: false, isThinking: false, id: event.message_id || m.id }

        default:
          return m
      }
    }))
  }

  // CoT 推理过程面板（可折叠）
  const CotPanel = ({ steps, isStreaming }) => {
    const [expanded, setExpanded] = useState(false)

    const handleDownloadFile = (result) => {
      if (!result?.file_content_base64) return
      try {
        const byteCharacters = atob(result.file_content_base64)
        const byteNumbers = new Array(byteCharacters.length)
        for (let i = 0; i < byteCharacters.length; i++) {
          byteNumbers[i] = byteCharacters.charCodeAt(i)
        }
        const byteArray = new Uint8Array(byteNumbers)
        const blob = new Blob([byteArray], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = result.filename || 'export.xlsx'
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        URL.revokeObjectURL(url)
      } catch (err) {
        console.error('下载文件失败:', err)
      }
    }

    // 统计信息
    const totalSteps = steps.length
    const toolSteps = steps.filter(s => s.type === 'tool_call')
    const doneSteps = steps.filter(s => s.status === 'done').length
    const runningStep = steps.find(s => s.status === 'running')
    const hasError = steps.some(s => s.status === 'error')

    return (
      <div className="mb-4 bg-white border border-gray-200 rounded-xl overflow-hidden">
        {/* 折叠头部 - 进度条样式 */}
        <div
          className="flex items-center gap-3 px-4 py-3 bg-gray-50 cursor-pointer hover:bg-gray-100 transition"
          onClick={() => setExpanded(!expanded)}
        >
          <div className={`w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 ${
            hasError ? 'bg-red-100' : isStreaming ? 'bg-primary-100' : 'bg-green-100'
          }`}>
            {isStreaming ? (
              <Loader2 size={14} className="text-primary-600 animate-spin" />
            ) : hasError ? (
              <XCircle size={14} className="text-red-600" />
            ) : (
              <Sparkles size={14} className="text-green-600" />
            )}
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex items-center justify-between mb-1">
              <span className="text-sm font-medium text-gray-700">
                {isStreaming ? '推理中...' : '推理完成'}
              </span>
              <span className="text-xs text-gray-400">
                {toolSteps.length} 个工具调用
              </span>
            </div>
            {/* 进度条 */}
            <div className="flex items-center gap-1.5">
              {steps.map((step, i) => (
                <div key={i} className="flex items-center">
                  <div className={`w-2 h-2 rounded-full flex-shrink-0 ${
                    step.status === 'done'
                      ? step.type === 'tool_call' ? 'bg-green-500' : 'bg-green-400'
                      : step.status === 'error'
                        ? 'bg-red-500'
                        : 'bg-primary-500 animate-pulse'
                  }`} />
                  {i < steps.length - 1 && (
                    <div className={`w-3 h-0.5 ${
                      step.status === 'done' ? 'bg-green-300' : 'bg-gray-200'
                    }`} />
                  )}
                </div>
              ))}
            </div>
          </div>

          {expanded ? (
            <ChevronDown size={16} className="text-gray-400 flex-shrink-0" />
          ) : (
            <ChevronRight size={16} className="text-gray-400 flex-shrink-0" />
          )}
        </div>

        {/* 展开的详细内容 */}
        {expanded && (
          <div className="p-4 border-t border-gray-100 bg-gray-50/50">
            {steps.map((step, i) => (
              <TimelineStep
                key={step.id || i}
                step={step}
                isLast={i === steps.length - 1}
              />
            ))}
          </div>
        )}
      </div>
    )
  }

  // 时间线样式的CoT步骤组件
  const TimelineStep = ({ step, isLast }) => {
    return (
      <div className="flex gap-3">
        {/* 时间线左侧 */}
        <div className="flex flex-col items-center">
          <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
            step.status === 'done'
              ? 'bg-green-100'
              : step.status === 'error'
                ? 'bg-red-100'
                : 'bg-primary-100'
          }`}>
            {step.type === 'thinking' && (
              step.status === 'running'
                ? <Loader2 size={14} className="text-primary-600 animate-spin" />
                : <Brain size={14} className="text-primary-600" />
            )}
            {step.type === 'tool_call' && (
              step.status === 'done'
                ? <CheckCircle2 size={14} className="text-green-600" />
                : step.status === 'error'
                  ? <XCircle size={14} className="text-red-600" />
                  : <Wrench size={14} className="text-primary-600 animate-pulse" />
            )}
          </div>
          {!isLast && (
            <div className={`w-0.5 flex-1 min-h-[20px] ${
              step.status === 'done' ? 'bg-green-200' : 'bg-gray-200'
            }`} />
          )}
        </div>

        {/* 时间线右侧内容 */}
        <div className="flex-1 pb-4">
          {step.type === 'thinking' && (
            <div className="py-1">
              <div className="text-sm font-medium text-gray-700 mb-1">
                {step.status === 'running' ? '思考中...' : '思考完成'}
              </div>
              {step.content && step.content !== '思考中...' && (
                <div className="text-sm text-gray-500 bg-gray-50 px-3 py-2 rounded-lg whitespace-pre-wrap">
                  {step.content}
                </div>
              )}
            </div>
          )}

          {step.type === 'tool_call' && (
            <div className="bg-white border border-gray-200 rounded-lg overflow-hidden">
              <div className="flex items-center justify-between px-3 py-2 bg-gray-50 border-b border-gray-100">
                <div className="flex items-center gap-2">
                  <Wrench size={14} className="text-primary-500" />
                  <span className="text-sm font-medium text-gray-700">{step.toolDisplay}</span>
                </div>
                {step.status === 'running' && (
                  <span className="text-xs text-primary-500 flex items-center gap-1">
                    <Loader2 size={12} className="animate-spin" />
                    执行中
                  </span>
                )}
                {step.status === 'done' && (
                  <span className="text-xs text-green-600">已完成</span>
                )}
                {step.status === 'error' && (
                  <span className="text-xs text-red-600">执行失败</span>
                )}
              </div>
              <div className="px-3 py-2 space-y-2">
                <div>
                  <div className="text-xs text-gray-400 mb-1">调用参数</div>
                  <div className="text-xs font-mono bg-gray-50 px-2 py-1.5 rounded text-gray-600 break-all">
                    {JSON.stringify(step.params)}
                  </div>
                </div>
                {step.summary && (
                  <div>
                    <div className="text-xs text-gray-400 mb-1">执行结果</div>
                    <div className="text-xs text-gray-600 bg-green-50 px-2 py-1.5 rounded border border-green-100">
                      {step.summary}
                    </div>
                  </div>
                )}
                {step.result?.file_content_base64 && (
                  <div className="pt-2 border-t border-gray-100">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2 text-xs text-gray-600">
                        <FileText size={14} className="text-green-600" />
                        <span className="font-medium">{step.result.filename || '导出文件'}</span>
                        {step.result.file_size && (
                          <span className="text-gray-400">
                            {(step.result.file_size / 1024).toFixed(1)} KB
                          </span>
                        )}
                      </div>
                      <button
                        onClick={() => handleDownloadFile(step.result)}
                        className="flex items-center gap-1 px-3 py-1.5 bg-green-600 hover:bg-green-700 text-white text-xs font-medium rounded-md transition-colors"
                      >
                        <Download size={12} />
                        下载文件
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    )
  }

  // Markdown组件样式覆盖
  const markdownComponents = {
    table: ({ children }) => (
      <div className="overflow-x-auto my-3">
        <table className="min-w-full border-collapse border border-gray-200 text-sm">
          {children}
        </table>
      </div>
    ),
    th: ({ children }) => (
      <th className="border border-gray-200 px-3 py-2 bg-gray-50 font-semibold text-left">
        {children}
      </th>
    ),
    td: ({ children }) => (
      <td className="border border-gray-200 px-3 py-2">
        {children}
      </td>
    ),
    h1: ({ children }) => <h1 className="text-xl font-bold mt-4 mb-2 text-gray-800">{children}</h1>,
    h2: ({ children }) => <h2 className="text-lg font-bold mt-3 mb-2 text-gray-800">{children}</h2>,
    h3: ({ children }) => <h3 className="text-base font-bold mt-2 mb-1 text-gray-700">{children}</h3>,
    p: ({ children }) => <p className="mb-2 leading-relaxed">{children}</p>,
    ul: ({ children }) => <ul className="list-disc pl-5 mb-2 space-y-1">{children}</ul>,
    ol: ({ children }) => <ol className="list-decimal pl-5 mb-2 space-y-1">{children}</ol>,
    li: ({ children }) => <li className="leading-relaxed">{children}</li>,
    strong: ({ children }) => <strong className="font-semibold text-gray-900">{children}</strong>,
    hr: () => <hr className="my-4 border-gray-200" />,
    blockquote: ({ children }) => (
      <blockquote className="border-l-4 border-primary-300 pl-4 py-1 my-2 text-gray-600 bg-primary-50/50">
        {children}
      </blockquote>
    ),
    code: ({ children }) => (
      <code className="bg-gray-100 px-1.5 py-0.5 rounded text-sm font-mono text-primary-700">
        {children}
      </code>
    ),
    pre: ({ children }) => (
      <pre className="bg-gray-900 text-gray-100 p-3 rounded-lg overflow-x-auto my-2 text-sm">
        {children}
      </pre>
    ),
  }

  return (
    <div className="flex flex-col h-full">
      {/* 顶部标题栏 */}
      <div className="h-16 border-b border-gray-200 bg-white px-6 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-800">智能对话</h1>
          <p className="text-sm text-gray-500">AI数据分析助手，帮你快速查询和分析数据</p>
        </div>
        <button
          onClick={startNewChat}
          className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-gray-600 hover:text-primary-600 hover:bg-primary-50 rounded-lg transition"
        >
          <Plus size={16} />
          新对话
        </button>
      </div>

      {/* 错误提示 */}
      {error && (
        <div className="mx-6 mt-4 p-3 bg-red-50 border border-red-200 rounded-lg flex items-center gap-2 text-red-600 text-sm">
          <AlertCircle size={16} />
          {error}
        </div>
      )}

      {/* 消息区 */}
      <div className="flex-1 overflow-y-auto px-6 py-4">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center">
              <div className="w-16 h-16 bg-primary-100 rounded-2xl flex items-center justify-center mb-4">
                <Bot size={32} className="text-primary-600" />
              </div>
              <h2 className="text-xl font-semibold text-gray-800 mb-2">你好，我是数据分析助手</h2>
              <p className="text-gray-500 mb-8">我可以帮你查询工时、人员、任务等数据</p>

              <div className="grid grid-cols-2 gap-3 w-full max-w-lg">
                {suggestions.map((s, i) => (
                  <button
                    key={i}
                    onClick={() => setInput(s.text)}
                    className="p-4 text-left bg-white border border-gray-200 rounded-xl hover:border-primary-300 hover:bg-primary-50 transition group"
                  >
                    <div className="text-sm text-gray-700 group-hover:text-primary-600">{s.label}</div>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto space-y-6">
              {messages.map((msg, idx) => (
                <div key={idx} className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : ''}`}>
                  {msg.role === 'assistant' && (
                    <div className="w-9 h-9 rounded-full bg-primary-100 flex items-center justify-center flex-shrink-0">
                      <Bot size={18} className="text-primary-600" />
                    </div>
                  )}
                  <div className={`max-w-[85%] ${msg.role === 'user' ? 'order-first' : ''}`}>
                    {/* CoT 推理过程 - 默认折叠 */}
                    {msg.role === 'assistant' && msg.steps && msg.steps.length > 0 && (
                      <CotPanel steps={msg.steps} isStreaming={msg.isStreaming} />
                    )}

                    {/* 消息内容 - Markdown渲染 */}
                    {msg.content && (
                      <div className={`px-4 py-3 rounded-2xl ${
                        msg.role === 'user'
                          ? 'bg-primary-600 text-white'
                          : 'bg-white border border-gray-200 text-gray-800'
                      }`}>
                        {msg.role === 'assistant' ? (
                          <div className="chat-markdown">
                            <ReactMarkdown
                              remarkPlugins={[remarkGfm]}
                              components={markdownComponents}
                            >
                              {msg.content}
                            </ReactMarkdown>
                            {msg.isStreaming && (
                              <span className="inline-block w-2 h-4 bg-gray-400 ml-1 animate-pulse align-middle" />
                            )}
                          </div>
                        ) : (
                          <>
                            {msg.content}
                            {msg.isStreaming && <span className="inline-block w-2 h-4 bg-white/50 ml-1 animate-pulse" />}
                          </>
                        )}
                      </div>
                    )}

                    {/* 导出文件下载卡片 */}
                    {msg.role === 'assistant' && msg.steps && (() => {
                      const exportSteps = msg.steps.filter(
                        s => s.type === 'tool_call' && s.result?.file_content_base64
                      )
                      if (exportSteps.length === 0) return null

                      const handleDownload = (result) => {
                        if (!result?.file_content_base64) return
                        try {
                          const byteCharacters = atob(result.file_content_base64)
                          const byteNumbers = new Array(byteCharacters.length)
                          for (let i = 0; i < byteCharacters.length; i++) {
                            byteNumbers[i] = byteCharacters.charCodeAt(i)
                          }
                          const byteArray = new Uint8Array(byteNumbers)
                          const blob = new Blob([byteArray], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
                          const url = URL.createObjectURL(blob)
                          const a = document.createElement('a')
                          a.href = url
                          a.download = result.filename || 'export.xlsx'
                          document.body.appendChild(a)
                          a.click()
                          document.body.removeChild(a)
                          URL.revokeObjectURL(url)
                        } catch (err) {
                          console.error('下载文件失败:', err)
                        }
                      }

                      return (
                        <div className="mt-3 space-y-2">
                          {exportSteps.map((step, i) => (
                            <div
                              key={i}
                              className="flex items-center justify-between px-4 py-3 bg-green-50 border border-green-200 rounded-xl"
                            >
                              <div className="flex items-center gap-3">
                                <div className="w-10 h-10 bg-green-500 rounded-lg flex items-center justify-center flex-shrink-0">
                                  <FileText size={18} className="text-white" />
                                </div>
                                <div>
                                  <div className="text-sm font-medium text-gray-800">
                                    {step.result.filename || '导出文件'}
                                  </div>
                                  <div className="text-xs text-gray-500 mt-0.5">
                                    Excel 文件
                                    {step.result.file_size && ` · ${(step.result.file_size / 1024).toFixed(1)} KB`}
                                    {step.result.total && ` · ${step.result.total} 条数据`}
                                  </div>
                                </div>
                              </div>
                              <button
                                onClick={() => handleDownload(step.result)}
                                className="flex items-center gap-1.5 px-4 py-2 bg-green-600 hover:bg-green-700 text-white text-sm font-medium rounded-lg transition-colors shadow-sm"
                              >
                                <Download size={16} />
                                下载
                              </button>
                            </div>
                          ))}
                        </div>
                      )
                    })()}

                    {/* 反馈按钮 - 仅对已完成的assistant消息显示 */}
                    {msg.role === 'assistant' && !msg.isStreaming && msg.content && (
                      <div className="flex items-center gap-1 mt-2 pl-1">
                        <button
                          onClick={() => handleQuickFeedback(msg, 'thumbs_up')}
                          className={`p-1.5 rounded-lg transition-colors ${
                            feedbackState[msg.id] === 'thumbs_up'
                              ? 'bg-green-100 text-green-600'
                              : 'text-gray-400 hover:text-green-600 hover:bg-green-50'
                          }`}
                          title="有帮助"
                        >
                          <ThumbsUp size={14} />
                        </button>
                        <button
                          onClick={() => handleQuickFeedback(msg, 'thumbs_down')}
                          className={`p-1.5 rounded-lg transition-colors ${
                            feedbackState[msg.id] === 'thumbs_down'
                              ? 'bg-red-100 text-red-600'
                              : 'text-gray-400 hover:text-red-600 hover:bg-red-50'
                          }`}
                          title="没帮助"
                        >
                          <ThumbsDown size={14} />
                        </button>
                      </div>
                    )}

                    {/* 反馈面板 - 点踩时弹出 */}
                    {feedbackPanelMsgId === msg.id && (
                      <div className="mt-3 p-4 bg-red-50 border border-red-200 rounded-xl">
                        <div className="flex items-center justify-between mb-3">
                          <span className="text-sm font-medium text-gray-800">反馈问题</span>
                          <button
                            onClick={() => setFeedbackPanelMsgId(null)}
                            className="p-1 text-gray-400 hover:text-gray-600"
                          >
                            <X size={14} />
                          </button>
                        </div>
                        <div className="mb-3">
                          <p className="text-xs text-gray-600 mb-2">问题类型（可选）</p>
                          <div className="flex flex-wrap gap-2">
                            {feedbackCategories.map(cat => (
                              <button
                                key={cat.value}
                                onClick={() => setFeedbackCategory(
                                  feedbackCategory === cat.value ? '' : cat.value
                                )}
                                className={`px-3 py-1 text-xs rounded-full border transition-colors ${
                                  feedbackCategory === cat.value
                                    ? 'bg-red-100 text-red-700 border-red-300'
                                    : 'bg-white text-gray-600 border-gray-200 hover:border-red-300'
                                }`}
                              >
                                {cat.label}
                              </button>
                            ))}
                          </div>
                        </div>
                        <div className="mb-3">
                          <p className="text-xs text-gray-600 mb-2">补充说明（可选）</p>
                          <textarea
                            value={feedbackComment}
                            onChange={(e) => setFeedbackComment(e.target.value)}
                            placeholder="请描述具体问题..."
                            rows={2}
                            className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg resize-none focus:ring-1 focus:ring-red-400 focus:border-red-400 outline-none"
                          />
                        </div>
                        <div className="flex justify-end gap-2">
                          <button
                            onClick={() => setFeedbackPanelMsgId(null)}
                            className="px-3 py-1.5 text-sm text-gray-600 hover:text-gray-800"
                          >
                            取消
                          </button>
                          <button
                            onClick={submitNegativeFeedback}
                            disabled={feedbackSubmitting}
                            className="px-4 py-1.5 text-sm bg-red-600 hover:bg-red-700 text-white rounded-lg disabled:opacity-50 transition-colors"
                          >
                            {feedbackSubmitting ? '提交中...' : '提交反馈'}
                          </button>
                        </div>
                      </div>
                    )}

                    {/* 如果没有内容且在加载中，显示思考中 */}
                    {!msg.content && msg.isStreaming && (
                      <div className="px-4 py-3 rounded-2xl bg-white border border-gray-200 text-gray-500">
                        <div className="flex items-center gap-2">
                          <Brain size={16} className="text-primary-500 animate-pulse" />
                          <span className="text-sm">思考中...</span>
                        </div>
                      </div>
                    )}
                  </div>
                  {msg.role === 'user' && (
                    <div className="w-9 h-9 rounded-full bg-gray-200 flex items-center justify-center flex-shrink-0">
                      <User size={18} className="text-gray-600" />
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* 输入区 */}
        <div className="border-t border-gray-200 bg-white p-4">
          <form onSubmit={handleSubmit} className="max-w-3xl mx-auto">
            <div className="flex gap-3">
              <input
                ref={inputRef}
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="输入你的问题，例如：查看本月各部门工时分布"
                className="flex-1 px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none transition"
                disabled={loading}
              />
              <button
                type="submit"
                disabled={loading || !input.trim()}
                className="px-6 py-3 bg-primary-600 text-white rounded-xl font-medium hover:bg-primary-700 transition disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
              >
                {loading ? <Loader2 size={18} className="animate-spin" /> : <Send size={18} />}
                发送
              </button>
            </div>
          </form>
        </div>
    </div>
  )
}
