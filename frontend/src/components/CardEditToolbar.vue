<script setup>
import { watch } from 'vue'
import { GripVertical, Pencil, Trash2 } from 'lucide-vue-next'
import { useConfirmAction } from '../composables/useConfirmAction'

const props = defineProps({
  sizeLabel: { type: String, required: true },
  nextSizeLabel: { type: String, default: '' },
  lockedSizeTitle: { type: String, default: '尺寸已锁定' },
  editTitle: { type: String, default: '编辑服务' },
  deleteTitle: { type: String, default: '删除服务' },
  active: { type: Boolean, default: true },
})

const emit = defineEmits(['toggle-size', 'edit', 'delete'])

const { isConfirming, trigger, reset } = useConfirmAction(3000)

function handleToggleSize(e) {
  e.preventDefault()
  e.stopPropagation()
  emit('toggle-size')
}

function handleEdit(e) {
  e.preventDefault()
  e.stopPropagation()
  emit('edit')
}

function handleDelete(e) {
  e.preventDefault()
  e.stopPropagation()
  trigger(() => emit('delete'))
}

watch(
  () => props.active,
  (isActive) => {
    if (!isActive) reset()
  }
)
</script>

<template>
  <div
    class="absolute z-10 top-2 right-2.5 gap-0.5 px-1.5 py-0.5 flex items-center rounded-xl bg-slate-100/95 dark:bg-[#1E1E25]/95 border border-black/[0.07] dark:border-white/[0.10] shadow-sm backdrop-blur-md"
  >
    <button
      type="button"
      class="drag-handle p-1 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 cursor-grab active:cursor-grabbing transition-colors"
      title="拖拽排序"
      aria-label="拖拽排序"
    >
      <GripVertical class="w-3.5 h-3.5" />
    </button>

    <div class="no-card-drag flex items-center gap-0.5">
      <button
        v-if="nextSizeLabel"
        type="button"
        class="px-1.5 py-0.5 rounded-lg text-[10px] font-mono font-semibold text-slate-600 dark:text-slate-300 hover:bg-black/[0.06] dark:hover:bg-white/10 transition-colors cursor-pointer"
        :title="`切换为 ${nextSizeLabel}`"
        @click="handleToggleSize"
      >
        {{ sizeLabel }}
      </button>
      <span
        v-else
        class="px-1.5 py-0.5 rounded-lg text-[10px] font-mono font-semibold text-slate-400 dark:text-slate-500 select-none cursor-not-allowed"
        :title="lockedSizeTitle"
      >
        {{ sizeLabel }}
      </span>

      <button
        type="button"
        class="p-1 rounded-lg text-slate-500 dark:text-slate-300 hover:text-blue-600 dark:hover:text-blue-400 hover:bg-blue-500/10 transition-colors cursor-pointer"
        :title="editTitle"
        :aria-label="editTitle"
        @click="handleEdit"
      >
        <Pencil class="w-3.5 h-3.5" />
      </button>

      <button
        type="button"
        class="rounded-lg transition-all flex items-center justify-center cursor-pointer"
        :class="
          isConfirming()
            ? 'px-2 py-0.5 bg-red-500 text-white text-[11px] font-medium hover:bg-red-600 shadow-sm'
            : 'p-1 text-slate-500 dark:text-slate-300 hover:text-red-500 hover:bg-red-500/10'
        "
        :title="isConfirming() ? '再次点击确认删除' : deleteTitle"
        :aria-label="deleteTitle"
        @click="handleDelete"
      >
        <span v-if="isConfirming()">确认?</span>
        <Trash2 v-else class="w-3.5 h-3.5" />
      </button>
    </div>
  </div>
</template>
