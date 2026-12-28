// SPDX-License-Identifier: GPL-3.0-only
// Device-free AHB lifetime and error-injection tests for the Android probe.
#define _Nonnull
#define _Nullable
#define __INTRODUCED_IN(x)
#include <assert.h>
#define main probe_main
#include "android_probe.c"
#undef main
struct AHardwareBuffer { AHardwareBuffer_Desc desc; };
static int fail, buffers, images, memories;
static const VkImage expected_image = (VkImage)1;
static const VkDeviceMemory expected_memory = (VkDeviceMemory)2;
static AHardwareBuffer ahb;

int AHardwareBuffer_isSupported(const AHardwareBuffer_Desc *d)
{
   assert(d->usage == (AHARDWAREBUFFER_USAGE_GPU_FRAMEBUFFER | AHARDWAREBUFFER_USAGE_GPU_SAMPLED_IMAGE));
   assert(d->layers == 1 && d->format == AHARDWAREBUFFER_FORMAT_R8G8B8A8_UNORM);
   return fail != 1;
}
int AHardwareBuffer_allocate(const AHardwareBuffer_Desc *d, AHardwareBuffer **out)
{
   if (fail == 2) return -1;
   ahb.desc = *d;
   ahb.desc.stride = (d->width + 63) & ~63;
   *out = &ahb;
   buffers++;
   return 0;
}
void AHardwareBuffer_describe(const AHardwareBuffer *b, AHardwareBuffer_Desc *d)
{
   assert(b == &ahb && buffers == 1);
   *d = b->desc;
}
void AHardwareBuffer_release(AHardwareBuffer *b)
{
   assert(b == &ahb && buffers == 1 && !images && !memories);
   --buffers;
}
static VkResult props(VkDevice d, const AHardwareBuffer *b, VkAndroidHardwareBufferPropertiesANDROID *p)
{
   assert(b == &ahb && buffers);
   if (fail == 3) return VK_ERROR_INVALID_EXTERNAL_HANDLE;
   p->allocationSize = fail == 4 ? 0 : 12345678;
   p->memoryTypeBits = fail == 5 ? 0 : 0xc;
   ((VkAndroidHardwareBufferFormatPropertiesANDROID *)p->pNext)->format =
      fail == 6 ? VK_FORMAT_R8_UNORM : VK_FORMAT_R8G8B8A8_UNORM;
   return VK_SUCCESS;
}
static VkResult create(VkDevice d, const VkImageCreateInfo *ci,
                       const VkAllocationCallbacks *a, VkImage *out)
{
   assert(ci->extent.width == ahb.desc.width && ci->extent.height == ahb.desc.height);
   assert(((const VkExternalMemoryImageCreateInfo *)ci->pNext)->handleTypes ==
          VK_EXTERNAL_MEMORY_HANDLE_TYPE_ANDROID_HARDWARE_BUFFER_BIT_ANDROID);
   if (fail == 7) return VK_ERROR_FORMAT_NOT_SUPPORTED;
   *out = expected_image;
   ++images;
   return VK_SUCCESS;
}
static void destroy(VkDevice d, VkImage image, const VkAllocationCallbacks *a)
{
   assert(images == 1 && image == expected_image);
   --images;
}
static VkResult alloc_mem(VkDevice d, const VkMemoryAllocateInfo *alloc,
                          const VkAllocationCallbacks *a, VkDeviceMemory *out)
{
   assert(alloc->memoryTypeIndex == 2 && alloc->allocationSize == 12345678 && images);
   const VkImportAndroidHardwareBufferInfoANDROID *import = alloc->pNext;
   assert(import->buffer == &ahb);
   assert(((const VkMemoryDedicatedAllocateInfo *)import->pNext)->image == expected_image);
   if (fail == 8) return VK_ERROR_INVALID_EXTERNAL_HANDLE;
   *out = expected_memory;
   ++memories;
   return VK_SUCCESS;
}
static void free_mem(VkDevice d, VkDeviceMemory memory, const VkAllocationCallbacks *a)
{
   assert(!images && memories == 1 && memory == expected_memory);
   --memories;
}
static VkResult bind_memory(VkDevice d, VkImage image, VkDeviceMemory memory, VkDeviceSize offset)
{
   assert(image == expected_image && memory == expected_memory && !offset);
   return fail == 9 ? VK_ERROR_MEMORY_MAP_FAILED : VK_SUCCESS;
}
static PFN_vkVoidFunction get_proc(VkDevice d, const char *name)
{
   if (fail == 10) return NULL;
#define PROC(n, f) if (!strcmp(name, "vk" #n)) { PFN_vk##n fn = f; return (PFN_vkVoidFunction)fn; }
   PROC(GetAndroidHardwareBufferPropertiesANDROID, props)
   PROC(CreateImage, create)
   PROC(DestroyImage, destroy)
   PROC(AllocateMemory, alloc_mem)
   PROC(FreeMemory, free_mem)
   PROC(BindImageMemory, bind_memory)
   assert(false);
   return NULL;
}
int main(void)
{
   for (fail = 0; fail <= 10; ++fail) {
      assert((check_import(get_proc, VK_NULL_HANDLE, 1920, 1080) == VK_SUCCESS) == !fail);
      assert((check_import(get_proc, VK_NULL_HANDLE, 1080, 1920) == VK_SUCCESS) == !fail);
      assert(!images && !memories && !buffers);
   }
   puts("22 AHB lifecycle cases passed");
   return 0;
}
