import { onMounted, toValue, watch } from 'vue'

// Cached feature detection for top-layer exit animation fallback (Firefox / Safari)
let supportsDisplayTransition

function canTransitionDisplay() {
  if (supportsDisplayTransition !== undefined) return supportsDisplayTransition
  if (!window.CSS?.supports?.('transition-behavior', 'allow-discrete') || !document.body) {
    return false
  }
  const probe = document.createElement('div')
  probe.style.cssText = 'transition: display 1s allow-discrete !important; display: block;'
  document.body.appendChild(probe)
  getComputedStyle(probe).display
  probe.style.display = 'none'
  supportsDisplayTransition = getComputedStyle(probe).display === 'block'
  probe.remove()
  return supportsDisplayTransition
}

function supportsTopLayerExit() {
  return window.CSS?.supports?.('overlay', 'auto') && canTransitionDisplay()
}

function isOutsideDialog(e, dialog) {
  if (!dialog || e.target !== dialog) return false
  const r = dialog.getBoundingClientRect()
  return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom
}

/**
 * Shared lifecycle & animation fallback for native modal <dialog> elements.
 */
export function useTopLayerDialog({ dialogRef, isOpen, onOpen, onClose }) {
  let pressedOutside = false

  async function closeTopLayer(element) {
    if (!element || !element.open) return
    if (!supportsTopLayerExit()) {
      if (element.hasAttribute('data-closing')) return
      element.setAttribute('data-closing', '')
      const animations = element.getAnimations({ subtree: true })
      if (animations.length > 0) {
        await Promise.race([
          Promise.allSettled(animations.map((a) => a.finished)),
          new Promise((r) => setTimeout(r, 350)),
        ])
      }
      if (!element.hasAttribute('data-closing')) return
      element.removeAttribute('data-closing')
    }
    if (element.open) element.close()
  }

  function openDialog() {
    const dialog = dialogRef.value
    if (!dialog) return
    dialog.removeAttribute('data-closing')
    onOpen?.()
    if (!dialog.open) dialog.showModal()
  }

  function requestClose() {
    closeTopLayer(dialogRef.value)
  }

  function handleNativeCancel(e) {
    if (!supportsTopLayerExit()) {
      e.preventDefault()
      closeTopLayer(dialogRef.value)
    }
  }

  function handlePointerDown(e) {
    if ('closedBy' in HTMLDialogElement.prototype) return
    pressedOutside = isOutsideDialog(e, dialogRef.value)
  }

  function handlePointerUp(e) {
    if ('closedBy' in HTMLDialogElement.prototype) return
    if (pressedOutside && isOutsideDialog(e, dialogRef.value)) {
      requestClose()
    }
    pressedOutside = false
  }

  function handleNativeClose() {
    dialogRef.value?.removeAttribute('data-closing')
    onClose?.()
  }

  watch(isOpen, (open) => {
    const dialog = dialogRef.value
    if (!dialog) return
    if (open) {
      openDialog()
    } else if (dialog.open) {
      closeTopLayer(dialog)
    }
  })

  onMounted(() => {
    if (toValue(isOpen)) {
      openDialog()
    }
  })

  return {
    requestClose,
    handleNativeCancel,
    handleNativeClose,
    handlePointerDown,
    handlePointerUp,
  }
}
