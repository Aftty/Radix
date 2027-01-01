// SPDX-License-Identifier: GPL-3.0-only
// Small Vulkan helpers for tests that run the real Turnip driver on Mesa's
// no-op Freedreno DRM shim. Nothing is executed by a GPU. The tests look at
// the command stream, the return codes and the allocations of the driver.
#pragma once
#include <dlfcn.h>
#include <cerrno>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>
#include <sys/ioctl.h>
#include <map>
#include "vulkan/vulkan.h"

#define CHECK(x) do { if (!(x)) { \
   fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x); exit(1); } } while (0)
#define OK(x) do { VkResult r_ = (x); if (r_ != VK_SUCCESS) { \
   fprintf(stderr, "%s:%d: %s = %d\n", __FILE__, __LINE__, #x, r_); exit(1); } } while (0)

// The driver's kernel calls pass through here on their way to the shim. This
// counts live BOs and lets a chosen allocation fail.
struct Kernel {
   std::map<uint32_t, uint64_t> live;
   uint64_t bytes = 0, allocations = 0, attempts = 0, last = 0;
   int64_t fail_after = -1;
};
inline Kernel kernel;

extern "C" __attribute__((visibility("default"))) int ioctl(int fd, unsigned long request, ...) noexcept
{
   static auto next = reinterpret_cast<int (*)(int, unsigned long, void *)>(dlsym(RTLD_NEXT, "ioctl"));
   va_list args;
   va_start(args, request);
   void *arg = va_arg(args, void *);
   va_end(args);
   struct GemNew { uint64_t size; uint32_t flags, handle; };
   struct GemClose { uint32_t handle, pad; };
   const bool drm = _IOC_TYPE(request) == 'd';
   const bool create = drm && _IOC_NR(request) == 0x42; // DRM_MSM_GEM_NEW
   kernel.attempts += create;
   if (create && kernel.fail_after >= 0 && kernel.fail_after-- == 0) {
      errno = ENOMEM;
      return -1;
   }
   uint32_t closed = drm && _IOC_NR(request) == 0x09 ? static_cast<GemClose *>(arg)->handle : 0;
   int r = next(fd, request, arg);
   if (r == 0 && create) {
      GemNew *n = static_cast<GemNew *>(arg);
      kernel.live[n->handle] = n->size;
      kernel.bytes += n->size;
      kernel.allocations++;
      kernel.last = n->size;
   } else if (r == 0 && closed) {
      kernel.bytes -= kernel.live[closed];
      kernel.live.erase(closed);
   }
   return r;
}

struct Vk {
   PFN_vkGetInstanceProcAddr gipa;
   VkInstance instance;
   VkPhysicalDevice phys;
   VkDevice dev;
   VkQueue queue;
   VkCommandPool pool;
   VkPhysicalDeviceMemoryProperties mem;
   std::string shaders;

   template <typename T> T fn(const char *name) const
   {
      T f = reinterpret_cast<T>(gipa(instance, name));
      if (!f) {
         fprintf(stderr, "missing %s\n", name);
         exit(1);
      }
      return f;
   }

   // `descriptors` adds descriptor buffers, YCbCr and DRM format modifiers.
   // `acceleration` adds acceleration structures, which not every GPU has.
   Vk(const char *icd, const char *shader_dir, bool descriptors = false, bool acceleration = false)
      : shaders(shader_dir)
   {
      void *lib = dlopen(icd, RTLD_NOW | RTLD_LOCAL);
      if (!lib) {
         fprintf(stderr, "%s\n", dlerror());
         exit(1);
      }
      gipa = reinterpret_cast<PFN_vkGetInstanceProcAddr>(
         dlsym(lib, "vk_icdGetInstanceProcAddr"));
      CHECK(gipa);
      VkApplicationInfo app = {VK_STRUCTURE_TYPE_APPLICATION_INFO};
      app.apiVersion = VK_API_VERSION_1_3;
      // The driver has options for translation layers, chosen by this name.
      app.pEngineName = getenv("TEST_ENGINE");
      app.engineVersion = VK_MAKE_VERSION(3, 2, 1);
      VkInstanceCreateInfo ici = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
      ici.pApplicationInfo = &app;
      instance = VK_NULL_HANDLE;
      OK(fn<PFN_vkCreateInstance>("vkCreateInstance")(&ici, nullptr, &instance));
      uint32_t n = 1;
      OK(fn<PFN_vkEnumeratePhysicalDevices>("vkEnumeratePhysicalDevices")(instance, &n, &phys));
      CHECK(n == 1);
      auto enumerate = fn<PFN_vkEnumerateDeviceExtensionProperties>("vkEnumerateDeviceExtensionProperties");
      OK(enumerate(phys, nullptr, &n, nullptr));
      std::vector<VkExtensionProperties> extensions(n);
      OK(enumerate(phys, nullptr, &n, extensions.data()));
      for (const auto &e : extensions) {
         CHECK(e.extensionName[0] != 0);
         CHECK(strcmp(e.extensionName, "VK_EXT_descriptor_heap") != 0);
         CHECK(strcmp(e.extensionName, "VK_KHR_shader_untyped_pointers") != 0);
      }
      fn<PFN_vkGetPhysicalDeviceMemoryProperties>("vkGetPhysicalDeviceMemoryProperties")(phys, &mem);

      VkPhysicalDeviceVulkan13Features f13 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES};
      f13.dynamicRendering = f13.synchronization2 = f13.maintenance4 = VK_TRUE;
      VkPhysicalDeviceExtendedDynamicState3FeaturesEXT eds3 =
         {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTENDED_DYNAMIC_STATE_3_FEATURES_EXT, &f13};
      eds3.extendedDynamicState3ColorWriteMask = VK_TRUE;
      VkPhysicalDeviceGraphicsPipelineLibraryFeaturesEXT gpl =
         {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_GRAPHICS_PIPELINE_LIBRARY_FEATURES_EXT, &eds3, VK_TRUE};
      VkPhysicalDeviceFeatures2 f2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &gpl};
      f2.features.robustBufferAccess = VK_FALSE;
      f2.features.multiDrawIndirect = VK_TRUE;
      f2.features.samplerAnisotropy = VK_TRUE;
      VkPhysicalDeviceVulkan12Features f12 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
      f12.bufferDeviceAddress = VK_TRUE;
      VkPhysicalDeviceSamplerYcbcrConversionFeatures ycbcr =
         {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SAMPLER_YCBCR_CONVERSION_FEATURES, &f12, VK_TRUE};
      VkPhysicalDeviceDescriptorBufferFeaturesEXT db =
         {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DESCRIPTOR_BUFFER_FEATURES_EXT, &ycbcr, VK_TRUE};
      VkPhysicalDeviceAccelerationStructureFeaturesKHR as =
         {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_FEATURES_KHR, &f12, VK_TRUE};
      if (descriptors)
         f13.pNext = &db;
      if (acceleration)
         f13.pNext = &as;
      float prio = 1;
      VkDeviceQueueCreateInfo q = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
      q.queueCount = 1;
      q.pQueuePriorities = &prio;
      VkDeviceCreateInfo dci = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, &f2};
      dci.queueCreateInfoCount = 1;
      dci.pQueueCreateInfos = &q;
      const char *ext[] = {"VK_KHR_pipeline_library", "VK_EXT_graphics_pipeline_library",
                           "VK_EXT_extended_dynamic_state3", "VK_EXT_descriptor_buffer",
                           "VK_EXT_image_drm_format_modifier"};
      dci.enabledExtensionCount = descriptors ? 5 : 3;
      dci.ppEnabledExtensionNames = ext;
      const char *as_ext[] = {ext[0], ext[1], ext[2], "VK_KHR_acceleration_structure",
                              "VK_KHR_deferred_host_operations"};
      if (acceleration) {
         dci.enabledExtensionCount = 5;
         dci.ppEnabledExtensionNames = as_ext;
      }
      OK(fn<PFN_vkCreateDevice>("vkCreateDevice")(phys, &dci, nullptr, &dev));
      fn<PFN_vkGetDeviceQueue>("vkGetDeviceQueue")(dev, 0, 0, &queue);
      VkCommandPoolCreateInfo pci = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
      pci.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
      OK(fn<PFN_vkCreateCommandPool>("vkCreateCommandPool")(dev, &pci, nullptr, &pool));
   }

   VkShaderModule shader(const char *name) const
   {
      std::ifstream f(shaders + "/" + name + ".spv", std::ios::binary);
      std::vector<char> code((std::istreambuf_iterator<char>(f)), {});
      CHECK(!code.empty());
      VkShaderModuleCreateInfo ci = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
      ci.codeSize = code.size();
      ci.pCode = reinterpret_cast<const uint32_t *>(code.data());
      VkShaderModule m;
      OK(fn<PFN_vkCreateShaderModule>("vkCreateShaderModule")(dev, &ci, nullptr, &m));
      return m;
   }

   VkDeviceMemory alloc(const VkMemoryRequirements &req) const
   {
      VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
      ai.allocationSize = req.size;
      ai.memoryTypeIndex = 0;
      CHECK(req.memoryTypeBits & 1);
      VkDeviceMemory m;
      OK(fn<PFN_vkAllocateMemory>("vkAllocateMemory")(dev, &ai, nullptr, &m));
      return m;
   }

   VkImage bound_image(const VkImageCreateInfo &ci) const
   {
      VkImage img;
      OK(fn<PFN_vkCreateImage>("vkCreateImage")(dev, &ci, nullptr, &img));
      VkMemoryRequirements req;
      fn<PFN_vkGetImageMemoryRequirements>("vkGetImageMemoryRequirements")(dev, img, &req);
      OK(fn<PFN_vkBindImageMemory>("vkBindImageMemory")(dev, img, alloc(req), 0));
      return img;
   }

   // `views` makes the image mutable, with these formats for its views.
   VkImageView image(VkFormat format, VkImageUsageFlags usage, VkImageAspectFlags aspect,
                     uint32_t w = 256, uint32_t h = 256,
                     const std::vector<VkFormat> &views = {}) const
   {
      VkImageFormatListCreateInfo list = {VK_STRUCTURE_TYPE_IMAGE_FORMAT_LIST_CREATE_INFO};
      list.viewFormatCount = views.size();
      list.pViewFormats = views.data();
      VkImageCreateInfo ci = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
      ci.imageType = VK_IMAGE_TYPE_2D;
      ci.format = format;
      ci.extent = {w, h, 1};
      ci.mipLevels = ci.arrayLayers = 1;
      ci.samples = VK_SAMPLE_COUNT_1_BIT;
      ci.usage = usage;
      if (!views.empty()) {
         ci.flags = VK_IMAGE_CREATE_MUTABLE_FORMAT_BIT;
         ci.pNext = &list;
      }
      VkImage img = bound_image(ci);
      VkImageViewCreateInfo vi = {VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
      vi.image = img;
      vi.viewType = VK_IMAGE_VIEW_TYPE_2D;
      vi.format = format;
      vi.subresourceRange = {aspect, 0, 1, 0, 1};
      VkImageView view;
      OK(fn<PFN_vkCreateImageView>("vkCreateImageView")(dev, &vi, nullptr, &view));
      return view;
   }

   VkBuffer buffer(VkDeviceSize size, VkBufferUsageFlags usage) const
   {
      VkBufferCreateInfo ci = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
      ci.size = size;
      ci.usage = usage;
      VkBuffer b;
      OK(fn<PFN_vkCreateBuffer>("vkCreateBuffer")(dev, &ci, nullptr, &b));
      VkMemoryRequirements req;
      fn<PFN_vkGetBufferMemoryRequirements>("vkGetBufferMemoryRequirements")(dev, b, &req);
      OK(fn<PFN_vkBindBufferMemory>("vkBindBufferMemory")(dev, b, alloc(req), 0));
      return b;
   }

   VkCommandBuffer cmd(VkCommandBufferLevel level = VK_COMMAND_BUFFER_LEVEL_PRIMARY) const
   {
      VkCommandBufferAllocateInfo ai = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
      ai.commandPool = pool;
      ai.level = level;
      ai.commandBufferCount = 1;
      VkCommandBuffer c;
      OK(fn<PFN_vkAllocateCommandBuffers>("vkAllocateCommandBuffers")(dev, &ai, &c));
      return c;
   }
   void begin(VkCommandBuffer c) const
   {
      VkCommandBufferBeginInfo bi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
      OK(fn<PFN_vkBeginCommandBuffer>("vkBeginCommandBuffer")(c, &bi));
   }
   void end(VkCommandBuffer c) const
   {
      OK(fn<PFN_vkEndCommandBuffer>("vkEndCommandBuffer")(c));
   }
   void submit(const std::vector<VkCommandBuffer> &c) const
   {
      VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO};
      si.commandBufferCount = c.size();
      si.pCommandBuffers = c.data();
      OK(fn<PFN_vkQueueSubmit>("vkQueueSubmit")(queue, 1, &si, VK_NULL_HANDLE));
      OK(fn<PFN_vkQueueWaitIdle>("vkQueueWaitIdle")(queue));
   }

   void rendering(VkCommandBuffer c, VkImageView color, VkImageView depth,
                  VkRenderingFlags flags = 0) const
   {
      rendering(c, std::vector<VkImageView>(color ? 1 : 0, color), depth, flags);
   }
   // Clears if `size` is 0 or positive, loads and renders to -size otherwise.
   void rendering(VkCommandBuffer c, const std::vector<VkImageView> &colors, VkImageView depth,
                  VkRenderingFlags flags = 0, int size = 256, bool stencil = false) const
   {
      VkRenderingAttachmentInfo ca = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};
      ca.imageLayout = VK_IMAGE_LAYOUT_GENERAL;
      ca.loadOp = size < 0 ? VK_ATTACHMENT_LOAD_OP_LOAD : VK_ATTACHMENT_LOAD_OP_CLEAR;
      ca.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
      VkRenderingAttachmentInfo da = ca;
      da.imageView = depth;
      da.clearValue.depthStencil.depth = 1;
      std::vector<VkRenderingAttachmentInfo> cas(colors.size(), ca);
      for (size_t i = 0; i < colors.size(); i++)
         cas[i].imageView = colors[i];
      VkRenderingInfo ri = {VK_STRUCTURE_TYPE_RENDERING_INFO};
      ri.flags = flags;
      const uint32_t extent = abs(size);
      ri.renderArea = {{0, 0}, {extent, extent}};
      ri.layerCount = 1;
      ri.colorAttachmentCount = cas.size();
      ri.pColorAttachments = cas.data();
      ri.pDepthAttachment = depth ? &da : nullptr;
      ri.pStencilAttachment = stencil ? &da : nullptr;
      fn<PFN_vkCmdBeginRendering>("vkCmdBeginRendering")(c, &ri);
   }
   void end_rendering(VkCommandBuffer c) const
   {
      fn<PFN_vkCmdEndRendering>("vkCmdEndRendering")(c);
   }

   VkPipelineLayout layout(const std::vector<VkDescriptorSetLayout> &sets,
                           VkPipelineLayoutCreateFlags flags = 0,
                           VkResult *result = nullptr) const
   {
      VkPipelineLayoutCreateInfo ci = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
      ci.flags = flags;
      ci.setLayoutCount = sets.size();
      ci.pSetLayouts = sets.data();
      VkPipelineLayout l = VK_NULL_HANDLE;
      VkResult r = fn<PFN_vkCreatePipelineLayout>("vkCreatePipelineLayout")(dev, &ci, nullptr, &l);
      if (result)
         *result = r;
      else
         OK(r);
      return l;
   }

   VkDescriptorSetLayout set_layout(VkDescriptorType type, uint32_t count,
                                    VkDescriptorSetLayoutCreateFlags flags = 0) const
   {
      VkDescriptorSetLayoutBinding b = {0, type, count, VK_SHADER_STAGE_ALL, nullptr};
      VkDescriptorSetLayoutCreateInfo ci = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
      ci.flags = flags;
      ci.bindingCount = count ? 1 : 0;
      ci.pBindings = &b;
      VkDescriptorSetLayout l;
      OK(fn<PFN_vkCreateDescriptorSetLayout>("vkCreateDescriptorSetLayout")(dev, &ci, nullptr, &l));
      return l;
   }
   VkDescriptorPool descriptor_pool() const
   {
      VkDescriptorPoolSize sizes[] = {{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 64},
                                      {VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER, 64},
                                      {VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER_DYNAMIC, 16},
                                      {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER_DYNAMIC, 16}};
      VkDescriptorPoolCreateInfo ci = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
      ci.maxSets = 32;
      ci.poolSizeCount = 4;
      ci.pPoolSizes = sizes;
      VkDescriptorPool p;
      OK(fn<PFN_vkCreateDescriptorPool>("vkCreateDescriptorPool")(dev, &ci, nullptr, &p));
      return p;
   }
   VkDescriptorSet descriptor_set(VkDescriptorPool p, VkDescriptorSetLayout l,
                                  VkDescriptorType type, uint32_t count, VkBuffer buf) const
   {
      VkDescriptorSetAllocateInfo ai = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
      ai.descriptorPool = p;
      ai.descriptorSetCount = 1;
      ai.pSetLayouts = &l;
      VkDescriptorSet s;
      OK(fn<PFN_vkAllocateDescriptorSets>("vkAllocateDescriptorSets")(dev, &ai, &s));
      std::vector<VkDescriptorBufferInfo> bi(count, {buf, 0, 256});
      VkWriteDescriptorSet w = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
      w.dstSet = s;
      w.descriptorCount = count;
      w.descriptorType = type;
      w.pBufferInfo = bi.data();
      if (count)
         fn<PFN_vkUpdateDescriptorSets>("vkUpdateDescriptorSets")(dev, 1, &w, 0, nullptr);
      return s;
   }

   struct Gfx {
      const char *vs = "full.vert", *fs = nullptr;
      VkFormat color = VK_FORMAT_UNDEFINED, depth = VK_FORMAT_UNDEFINED;
      bool blend_constants_dynamic = true;
      bool blend = false;
      uint32_t targets = 1;
      bool mask_dynamic = false;
      bool vertex_input = false;
      VkCompareOp compare = VK_COMPARE_OP_LESS;
      bool depth_write = true, stencil = false;
      VkPipelineLayout layout = VK_NULL_HANDLE;
      // Create a library with this part of the state, or link libraries.
      VkGraphicsPipelineLibraryFlagsEXT library = 0;
      std::vector<VkPipeline> link;
   };

   VkPipeline link(const Gfx &g) const
   {
      VkPipelineLibraryCreateInfoKHR li = {VK_STRUCTURE_TYPE_PIPELINE_LIBRARY_CREATE_INFO_KHR};
      li.libraryCount = g.link.size();
      li.pLibraries = g.link.data();
      VkGraphicsPipelineCreateInfo ci = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO, &li};
      ci.layout = g.layout;
      VkPipeline p;
      OK(fn<PFN_vkCreateGraphicsPipelines>("vkCreateGraphicsPipelines")(dev, VK_NULL_HANDLE, 1, &ci, nullptr, &p));
      return p;
   }

   VkPipeline graphics(const Gfx &g) const
   {
      VkPipelineShaderStageCreateInfo st[2] = {};
      st[0].sType = st[1].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
      st[0].stage = VK_SHADER_STAGE_VERTEX_BIT;
      st[0].module = shader(g.vs);
      st[1].stage = VK_SHADER_STAGE_FRAGMENT_BIT;
      st[0].pName = st[1].pName = "main";
      if (g.fs)
         st[1].module = shader(g.fs);
      VkPipelineVertexInputStateCreateInfo vi = {VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
      VkVertexInputBindingDescription binding = {0, 16, VK_VERTEX_INPUT_RATE_VERTEX};
      VkVertexInputAttributeDescription attr = {0, 0, VK_FORMAT_R32G32B32A32_SFLOAT, 0};
      if (g.vertex_input) {
         vi.vertexBindingDescriptionCount = vi.vertexAttributeDescriptionCount = 1;
         vi.pVertexBindingDescriptions = &binding;
         vi.pVertexAttributeDescriptions = &attr;
      }
      VkPipelineInputAssemblyStateCreateInfo ia = {VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO};
      ia.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
      VkViewport vp = {0, 0, 256, 256, 0, 1};
      VkRect2D sc = {{0, 0}, {256, 256}};
      VkPipelineViewportStateCreateInfo vs = {VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO};
      vs.viewportCount = vs.scissorCount = 1;
      vs.pViewports = &vp;
      vs.pScissors = &sc;
      VkPipelineRasterizationStateCreateInfo rs = {VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO};
      rs.lineWidth = 1;
      VkPipelineMultisampleStateCreateInfo ms = {VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO};
      ms.rasterizationSamples = VK_SAMPLE_COUNT_1_BIT;
      VkPipelineDepthStencilStateCreateInfo ds = {VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO};
      ds.depthTestEnable = VK_TRUE;
      ds.depthWriteEnable = g.depth_write;
      ds.depthCompareOp = g.compare;
      ds.stencilTestEnable = g.stencil;
      ds.front.compareOp = ds.back.compareOp = VK_COMPARE_OP_ALWAYS;
      ds.front.writeMask = ds.back.writeMask = 0xff;
      ds.front.passOp = ds.back.passOp = VK_STENCIL_OP_INCREMENT_AND_CLAMP;
      VkPipelineColorBlendAttachmentState ba = {};
      ba.colorWriteMask = 0xf;
      ba.blendEnable = g.blend;
      ba.srcColorBlendFactor = VK_BLEND_FACTOR_CONSTANT_COLOR;
      ba.dstColorBlendFactor = VK_BLEND_FACTOR_ONE_MINUS_CONSTANT_COLOR;
      VkPipelineColorBlendStateCreateInfo cb = {VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO};
      cb.logicOp = VK_LOGIC_OP_MAX_ENUM; // Ignored while logic operations are disabled.
      std::vector<VkPipelineColorBlendAttachmentState> bas(g.targets, ba);
      cb.attachmentCount = g.targets;
      cb.pAttachments = bas.data();
      for (float &c : cb.blendConstants)
         c = 0.125f;
      std::vector<VkDynamicState> dyn;
      if (g.blend_constants_dynamic)
         dyn.push_back(VK_DYNAMIC_STATE_BLEND_CONSTANTS);
      if (g.vertex_input)
         dyn.push_back(VK_DYNAMIC_STATE_VERTEX_INPUT_BINDING_STRIDE);
      if (g.mask_dynamic)
         dyn.push_back(VK_DYNAMIC_STATE_COLOR_WRITE_MASK_EXT);
      VkPipelineDynamicStateCreateInfo dy = {VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO};
      dy.dynamicStateCount = dyn.size();
      dy.pDynamicStates = dyn.data();
      VkPipelineRenderingCreateInfo rc = {VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO};
      std::vector<VkFormat> formats(g.targets, g.color);
      rc.colorAttachmentCount = g.color ? g.targets : 0;
      rc.pColorAttachmentFormats = formats.data();
      rc.depthAttachmentFormat = g.depth;
      if (g.stencil)
         rc.stencilAttachmentFormat = g.depth;
      VkGraphicsPipelineCreateInfo ci = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO, &rc};
      ci.stageCount = g.fs ? 2 : 1;
      ci.pStages = st;
      ci.pVertexInputState = &vi;
      ci.pInputAssemblyState = &ia;
      ci.pViewportState = &vs;
      ci.pRasterizationState = &rs;
      ci.pMultisampleState = &ms;
      ci.pDepthStencilState = g.depth ? &ds : nullptr;
      ci.pColorBlendState = g.color ? &cb : nullptr;
      ci.pDynamicState = &dy;
      ci.layout = g.layout ? g.layout : layout({});
      VkGraphicsPipelineLibraryCreateInfoEXT lib =
         {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_LIBRARY_CREATE_INFO_EXT, nullptr, g.library};
      if (g.library) {
         rc.pNext = &lib;
         ci.flags = VK_PIPELINE_CREATE_LIBRARY_BIT_KHR;
         if ((g.library & VK_GRAPHICS_PIPELINE_LIBRARY_FRAGMENT_SHADER_BIT_EXT) &&
             !(g.library & VK_GRAPHICS_PIPELINE_LIBRARY_PRE_RASTERIZATION_SHADERS_BIT_EXT)) {
            ci.stageCount = 1;
            ci.pStages = &st[1];
         } else {
            if (!(g.library & VK_GRAPHICS_PIPELINE_LIBRARY_PRE_RASTERIZATION_SHADERS_BIT_EXT))
               ci.stageCount = 0;
            else if (!(g.library & VK_GRAPHICS_PIPELINE_LIBRARY_FRAGMENT_SHADER_BIT_EXT))
               ci.stageCount = 1;
         }
      }
      VkPipeline p;
      OK(fn<PFN_vkCreateGraphicsPipelines>("vkCreateGraphicsPipelines")(dev, VK_NULL_HANDLE, 1, &ci, nullptr, &p));
      return p;
   }

   VkPipeline compute(const char *name, VkPipelineLayout l) const
   {
      VkComputePipelineCreateInfo ci = {VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
      ci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};
      ci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT;
      ci.stage.module = shader(name);
      ci.stage.pName = "main";
      ci.layout = l;
      VkPipeline p;
      OK(fn<PFN_vkCreateComputePipelines>("vkCreateComputePipelines")(dev, VK_NULL_HANDLE, 1, &ci, nullptr, &p));
      return p;
   }
   void bind(VkCommandBuffer c, VkPipeline p,
             VkPipelineBindPoint point = VK_PIPELINE_BIND_POINT_GRAPHICS) const
   {
      fn<PFN_vkCmdBindPipeline>("vkCmdBindPipeline")(c, point, p);
   }
   void draw(VkCommandBuffer c, uint32_t vertices = 3) const
   {
      fn<PFN_vkCmdDraw>("vkCmdDraw")(c, vertices, 1, 0, 0);
   }
};
