// SPDX-License-Identifier: GPL-3.0-only
// Standalone Android shell diagnostic. No queue submissions or device writes.
// Only the explicitly selected, locally extracted Radix ICD is loaded.
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

/* Linux a8xx_catalog.c without the slice count, and the corresponding
 * KGSL three-slice IDs. These are observations, never Vulkan aliases. */
static unsigned
candidate(uint32_t chip)
{
   switch (chip) {
   case 0x44041400:
   case 0x44041430: return 845;
   case 0x44051401:
   case 0x44051431: return 850;
   default: return 0;
   }
}

#ifdef RADIX_PROBE_TEST
#include <assert.h>
int main(void)
{
   assert(candidate(0x44041400) == 845 && candidate(0x44041430) == 845);
   assert(candidate(0x44051401) == 850 && candidate(0x44051431) == 850);
   assert(!candidate(0x44041431) && !candidate(0x44051430));
   assert(!candidate(0x44050a21) && !candidate(0x44050a31));
   assert(!candidate(0x44041420) && !candidate(0x44051421));
   puts("10 diagnostic-only candidate ID checks passed");
   return 0;
}
#else
#define VK_USE_PLATFORM_ANDROID_KHR
#define VK_NO_PROTOTYPES
#include <android/hardware_buffer.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <hardware/hwvulkan.h>
#include <sys/ioctl.h>
#include <unistd.h>
#define __user
#include "msm_kgsl.h"

static bool
kgsl_info(void)
{
   int fd = open("/dev/kgsl-3d0", O_RDONLY | O_CLOEXEC);
   if (fd < 0)
      return false;
   struct kgsl_devinfo info = {0};
   struct kgsl_device_getproperty prop = {
      .type = KGSL_PROP_DEVICE_INFO, .value = &info, .sizebytes = sizeof(info),
   };
   bool ok = ioctl(fd, IOCTL_KGSL_DEVICE_GETPROPERTY, &prop) == 0;
   if (ok) {
      printf("KGSL chip=%08x GMEM_bytes=%" PRIu64 "\n", info.chip_id, (uint64_t)info.gmem_sizebytes);
      unsigned model = candidate(info.chip_id);
      if (model)
         printf("Candidate A%u nominal_GMEM_MiB=%u (unregistered)\n", model, model == 845 ? 12 : 18);
      uint32_t mode = 0;
      prop.type = KGSL_PROP_UBWC_MODE;
      prop.value = &mode;
      prop.sizebytes = sizeof(mode);
      if (ioctl(fd, IOCTL_KGSL_DEVICE_GETPROPERTY, &prop) == 0)
         printf("KGSL UBWC_mode=%u (GPU capability only)\n", mode);
   }
   close(fd);
   return ok;
}

#define DEVICE_PROC(name) \
   PFN_vk##name name = (PFN_vk##name)get(device, "vk" #name); \
   if (!name) return VK_ERROR_EXTENSION_NOT_PRESENT

static VkResult
check_import(PFN_vkGetDeviceProcAddr get, VkDevice device, uint32_t w, uint32_t h)
{
   DEVICE_PROC(GetAndroidHardwareBufferPropertiesANDROID);
   DEVICE_PROC(CreateImage);
   DEVICE_PROC(DestroyImage);
   DEVICE_PROC(AllocateMemory);
   DEVICE_PROC(FreeMemory);
   DEVICE_PROC(BindImageMemory);
   AHardwareBuffer_Desc desc = {
      .width = w, .height = h, .layers = 1, .format = AHARDWAREBUFFER_FORMAT_R8G8B8A8_UNORM,
      .usage = AHARDWAREBUFFER_USAGE_GPU_FRAMEBUFFER | AHARDWAREBUFFER_USAGE_GPU_SAMPLED_IMAGE,
   };
   AHardwareBuffer *buffer = NULL;
   if (!AHardwareBuffer_isSupported(&desc) || AHardwareBuffer_allocate(&desc, &buffer)) {
      puts("AHB allocation unavailable");
      return VK_ERROR_FORMAT_NOT_SUPPORTED;
   }
   AHardwareBuffer_describe(buffer, &desc);
   VkAndroidHardwareBufferFormatPropertiesANDROID fmt = {
      .sType = VK_STRUCTURE_TYPE_ANDROID_HARDWARE_BUFFER_FORMAT_PROPERTIES_ANDROID,
   };
   VkAndroidHardwareBufferPropertiesANDROID props = {
      .sType = VK_STRUCTURE_TYPE_ANDROID_HARDWARE_BUFFER_PROPERTIES_ANDROID, .pNext = &fmt,
   };
   const VkExternalMemoryImageCreateInfo ext = {
      .sType = VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_IMAGE_CREATE_INFO,
      .handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_ANDROID_HARDWARE_BUFFER_BIT_ANDROID,
   };
   const VkImageCreateInfo ci = {
      .sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .pNext = &ext, .imageType = VK_IMAGE_TYPE_2D,
      .format = VK_FORMAT_R8G8B8A8_UNORM, .extent = {w,h,1}, .mipLevels = 1, .arrayLayers = 1,
      .samples = VK_SAMPLE_COUNT_1_BIT, .tiling = VK_IMAGE_TILING_OPTIMAL,
      .usage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_SAMPLED_BIT,
      .sharingMode = VK_SHARING_MODE_EXCLUSIVE, .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED,
   };
   VkImage image = VK_NULL_HANDLE;
   VkDeviceMemory memory = VK_NULL_HANDLE;
   const char *step = "properties";
   VkResult result = GetAndroidHardwareBufferPropertiesANDROID(device, buffer, &props);
   if (result == VK_SUCCESS && (!props.memoryTypeBits || !props.allocationSize || fmt.format != ci.format))
      result = VK_ERROR_INVALID_EXTERNAL_HANDLE;
   if (result == VK_SUCCESS) {
      step = "image";
      result = CreateImage(device, &ci, NULL, &image);
   }
   if (result == VK_SUCCESS) {
      const VkMemoryDedicatedAllocateInfo dedicated = {
         .sType = VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO, .image = image,
      };
      const VkImportAndroidHardwareBufferInfoANDROID import = {
         .sType = VK_STRUCTURE_TYPE_IMPORT_ANDROID_HARDWARE_BUFFER_INFO_ANDROID,
         .pNext = &dedicated, .buffer = buffer,
      };
      const VkMemoryAllocateInfo alloc = {
         .sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = &import,
         .allocationSize = props.allocationSize, .memoryTypeIndex = __builtin_ctz(props.memoryTypeBits),
      };
      step = "import";
      result = AllocateMemory(device, &alloc, NULL, &memory);
      if (result == VK_SUCCESS) {
         step = "bind";
         result = BindImageMemory(device, image, memory, 0);
         DestroyImage(device, image, NULL);
         FreeMemory(device, memory, NULL);
      } else {
         DestroyImage(device, image, NULL);
      }
   }
   AHardwareBuffer_release(buffer);
   printf("AHB %ux%u stride_px=%u step=%s result=%d\n", w, h, desc.stride, step, result);
   return result;
}

#define INSTANCE_PROC(name) \
   PFN_vk##name name = (PFN_vk##name)get(instance, "vk" #name); \
   if (!name) return VK_ERROR_INITIALIZATION_FAILED

static VkResult
check_device(PFN_vkGetInstanceProcAddr get, VkInstance instance)
{
   INSTANCE_PROC(EnumeratePhysicalDevices);
   INSTANCE_PROC(GetPhysicalDeviceProperties2);
   INSTANCE_PROC(GetPhysicalDeviceQueueFamilyProperties);
   INSTANCE_PROC(CreateDevice);
   INSTANCE_PROC(DestroyDevice);
   INSTANCE_PROC(GetDeviceProcAddr);
   VkPhysicalDevice gpu;
   uint32_t count = 1;
   VkResult result = EnumeratePhysicalDevices(instance, &count, &gpu);
   if (result != VK_SUCCESS || count != 1)
      return result == VK_SUCCESS ? VK_ERROR_INCOMPATIBLE_DRIVER : result;
   VkPhysicalDeviceDriverProperties driver = {
      .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES,
   };
   VkPhysicalDeviceProperties2 props = {
      .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, .pNext = &driver,
   };
   GetPhysicalDeviceProperties2(gpu, &props);
   if (!strstr(driver.driverInfo, " / Radix "))
      return VK_ERROR_INCOMPATIBLE_DRIVER;
   printf("Vulkan GPU=%s driverInfo=%s\n", props.properties.deviceName, driver.driverInfo);
   VkQueueFamilyProperties family;
   count = 1;
   GetPhysicalDeviceQueueFamilyProperties(gpu, &count, &family);
   if (!count || !family.queueCount || !(family.queueFlags & VK_QUEUE_GRAPHICS_BIT))
      return VK_ERROR_INITIALIZATION_FAILED;
   const float priority = 1.0f;
   const VkDeviceQueueCreateInfo q = {
      .sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueFamilyIndex = 0,
      .queueCount = 1, .pQueuePriorities = &priority,
   };
   const char *exts[] = { VK_EXT_QUEUE_FAMILY_FOREIGN_EXTENSION_NAME,
                          VK_ANDROID_EXTERNAL_MEMORY_ANDROID_HARDWARE_BUFFER_EXTENSION_NAME };
   VkDeviceCreateInfo ci = {
      .sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .queueCreateInfoCount = 1,
      .pQueueCreateInfos = &q, .enabledExtensionCount = 2, .ppEnabledExtensionNames = exts,
   };
   VkDevice device;
   result = CreateDevice(gpu, &ci, NULL, &device);
   printf("Vulkan device with AHB result=%d\n", result);
   if (result == VK_ERROR_EXTENSION_NOT_PRESENT) {
      ci.enabledExtensionCount = 0;
      result = CreateDevice(gpu, &ci, NULL, &device);
      printf("Vulkan device without AHB result=%d\n", result);
      if (result == VK_SUCCESS) {
         DestroyDevice(device, NULL);
         return VK_ERROR_EXTENSION_NOT_PRESENT;
      }
   }
   if (result != VK_SUCCESS)
      return result;
   result = check_import(GetDeviceProcAddr, device, 1920, 1080);
   VkResult rotated = check_import(GetDeviceProcAddr, device, 1080, 1920);
   VkResult repeat = check_import(GetDeviceProcAddr, device, 1920, 1080);
   DestroyDevice(device, NULL);
   return result != VK_SUCCESS ? result : rotated != VK_SUCCESS ? rotated : repeat;
}

static VkResult
check_hal(void *library)
{
   hwvulkan_module_t *mod = dlsym(library, HAL_MODULE_INFO_SYM_AS_STR);
   hw_device_t *base = NULL;
   if (!mod || mod->common.tag != HARDWARE_MODULE_TAG ||
       !mod->common.id || strcmp(mod->common.id, HWVULKAN_HARDWARE_MODULE_ID) ||
       !mod->common.methods || !mod->common.methods->open ||
       mod->common.methods->open(&mod->common, HWVULKAN_DEVICE_0, &base) || !base)
      return VK_ERROR_INCOMPATIBLE_DRIVER;
   hwvulkan_device_t *hal = (hwvulkan_device_t *)base;
   const VkApplicationInfo app = {
      .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO, .pApplicationName = "RadixProbe",
      .apiVersion = VK_API_VERSION_1_2,
   };
   const VkInstanceCreateInfo ci = {
      .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app,
   };
   VkInstance instance;
   VkResult result = VK_ERROR_INITIALIZATION_FAILED;
   if (hal->CreateInstance && hal->GetInstanceProcAddr)
      result = hal->CreateInstance(&ci, NULL, &instance);
   printf("Vulkan instance result=%d\n", result);
   if (result == VK_SUCCESS) {
      PFN_vkDestroyInstance destroy = (PFN_vkDestroyInstance)
         hal->GetInstanceProcAddr(instance, "vkDestroyInstance");
      if (destroy) {
         result = check_device(hal->GetInstanceProcAddr, instance);
         destroy(instance, NULL);
      } else {
         result = VK_ERROR_INITIALIZATION_FAILED;
      }
   }
   if (base->close)
      base->close(base);
   return result;
}

int main(int argc, char **argv)
{
   if (argc > 2 || (argc == 2 && strcmp(argv[1], "--driver"))) {
      fputs("Usage: radix-probe [--driver]\n", stderr);
      return 2;
   }
   bool ok = kgsl_info();
   if (!ok)
      puts("KGSL unavailable");
   if (argc == 1)
      return ok ? 0 : 1;
   void *library = dlopen("./libvulkan_freedreno.so", RTLD_NOW | RTLD_LOCAL);
   if (!library) {
      puts("Local Radix ICD unavailable");
      return 1;
   }
   VkResult result = check_hal(library);
   dlclose(library);
   printf("ICD test result=%d\n", result);
   return result != VK_SUCCESS;
}
#endif
