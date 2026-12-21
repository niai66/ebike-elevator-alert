export function getErrorMessage(error, fallback = '请求处理失败') {
  return (
    error?.response?.data?.message ||
    error?.response?.data?.detail ||
    error?.message ||
    fallback
  )
}

