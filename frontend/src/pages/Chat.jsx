import { useState, useRef, useEffect } from 'react'
import { Send, Bot, User, Loader2, Wrench, AlertCircle, Brain, CheckCircle2, XCircle, Plus, ChevronDown, ChevronRight, Sparkles, Download, FileText } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

// 开发环境直接连后端，避免Vite代理SSE问题
const API_BASE = import.meta.env.DEV ? 'http://localhost:8080' : ''

export default function Chat() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [conversationId, setConversationId] = useState(null)
  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)
  const eventSourceRef = useRef(null)
  const streamEndedRef = useRef(false)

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
      if (eventSourceRef.current) {
        eventSourceRef.current.close()
      }
    }
  }, [])

  const startNewChat = () => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close()
      eventSourceRef.current = null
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

    // 关闭之前的连接
    if (eventSourceRef.current) {
      eventSourceRef.current.close()
      eventSourceRef.current = null
    }

    // 添加用户消息
    setMessages(prev => [...prev, { role: 'user', content: userMessage }])

    // 添加空的助手消息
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

    // 使用EventSource连接SSE（GET请求，更稳定）
    try {
      const token = localStorage.getItem('token')
      const encodedMessage = encodeURIComponent(userMessage)
      let url = `${API_BASE}/api/chat/stream?message=${encodedMessage}`

      // 如果有会话ID，带上
      if (conversationId) {
        url += `&conversation_id=${encodeURIComponent(conversationId)}`
      }

      // 由于EventSource不支持自定义header，我们用query参数传token
      const sseUrl = `${url}&token=${token}`

      const eventSource = new EventSource(sseUrl)
      eventSourceRef.current = eventSource

      eventSource.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          handleStreamEvent(assistantMsgId, data)

          // 如果是结束事件，关闭连接
          if (data.type === 'done' || data.type === 'error') {
            streamEndedRef.current = true
            eventSource.close()
            eventSourceRef.current = null
            setLoading(false)
            setMessages(prev => prev.map(m =>
              m.id === assistantMsgId ? { ...m, isStreaming: false, isThinking: false } : m
            ))
            inputRef.current?.focus()
          }
        } catch (err) {
          console.error('Parse error:', err)
        }
      }

      eventSource.onerror = (err) => {
        // 如果是正常结束后触发的error，忽略
        if (streamEndedRef.current) {
          return
        }

        console.error('SSE error:', err)
        setError('连接断开，请重试')
        setLoading(false)
        setMessages(prev => prev.map(m =>
          m.id === assistantMsgId ? { ...m, isStreaming: false, isThinking: false } : m
        ))
        if (eventSource.readyState === EventSource.CLOSED) {
          eventSourceRef.current = null
        }
      }
    } catch (err) {
      console.error('Chat error:', err)
      setError(err.message || '连接失败')
      setLoading(false)
      setMessages(prev => prev.map(m =>
        m.id === assistantMsgId
          ? { ...m, content: `连接出错: ${err.message}`, isStreaming: false, isThinking: false }
          : m
      ))
    }
  }

  const handleStreamEvent = (msgId, event) => {
    setMessages(prev => prev.map(m => {
      if (m.id !== msgId) return m

      switch (event.type) {
        case 'conversation_id':
          setConversationId(event.conversation_id)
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
          return { ...m, isStreaming: false, isThinking: false }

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
