import { onBeforeUnmount, ref } from 'vue'

/**
 * Shared 2-step inline confirmation helper with automatic timeout reset & cleanup.
 * Supports both single-target (key = true) and keyed multi-target (key = id) confirmation.
 */
export function useConfirmAction(timeoutMs = 3000) {
  const confirmingKey = ref(null)
  let timer = null

  function reset() {
    confirmingKey.value = null
    if (timer !== null) {
      window.clearTimeout(timer)
      timer = null
    }
  }

  function isConfirming(key = true) {
    return confirmingKey.value === key
  }

  function trigger(key, onConfirmed) {
    const targetKey = typeof key === 'function' ? true : key
    const callback = typeof key === 'function' ? key : onConfirmed

    if (confirmingKey.value !== targetKey) {
      reset()
      confirmingKey.value = targetKey
      timer = window.setTimeout(() => {
        confirmingKey.value = null
        timer = null
      }, timeoutMs)
      return false
    }

    reset()
    callback?.()
    return true
  }

  onBeforeUnmount(() => {
    reset()
  })

  return {
    confirmingKey,
    isConfirming,
    trigger,
    reset,
  }
}
