// SPDX-License-Identifier: GPL-3.0-only
// usage: driver ICD SHADERS SCENARIO. See test_driver.py for the checks.
#include "vk.h"
#include <chrono>

static const VkFormat COLOR = VK_FORMAT_R8G8B8A8_UNORM, DEPTH = VK_FORMAT_D32_SFLOAT;
static const VkImageUsageFlags COLOR_USE = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT,
                               DEPTH_USE = VK_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT;

// The value set by vkCmdSetBlendConstants stays valid when a pipeline that
// does not specify blend constants statically is bound. A pipeline without
// colour attachments has no colour blend state at all.
static void blend_constants(Vk &vk, const std::string &mode)
{
   VkImageView color = vk.image(COLOR, COLOR_USE, VK_IMAGE_ASPECT_COLOR_BIT);
   VkImageView depth = vk.image(DEPTH, DEPTH_USE, VK_IMAGE_ASPECT_DEPTH_BIT);
   Vk::Gfx g;
   g.fs = "color.frag";
   g.color = COLOR;
   g.blend = true;
   VkPipeline blended = vk.graphics(g);
   Vk::Gfx d;
   d.depth = DEPTH;
   VkPipeline depth_only = vk.graphics(d);

   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   const float constants[4] = {0.25f, 0.5f, 0.75f, 1.0f};
   vk.fn<PFN_vkCmdSetBlendConstants>("vkCmdSetBlendConstants")(c, constants);
   vk.rendering(c, color, VK_NULL_HANDLE);
   vk.bind(c, blended);
   vk.draw(c, 3);
   vk.end_rendering(c);
   if (mode == "static") {
      g.blend_constants_dynamic = false;
      vk.rendering(c, color, VK_NULL_HANDLE);
      vk.bind(c, vk.graphics(g));
      vk.draw(c, 6);
      vk.end_rendering(c);
   } else if (mode != "control") {
      vk.rendering(c, VK_NULL_HANDLE, depth);
      vk.bind(c, depth_only);
      vk.draw(c, 6);
      vk.end_rendering(c);
   }
   vk.rendering(c, color, VK_NULL_HANDLE);
   if (mode == "static" || mode == "same")
      vk.fn<PFN_vkCmdSetBlendConstants>("vkCmdSetBlendConstants")(c, constants);
   vk.bind(c, blended);
   vk.draw(c, 9);
   vk.end_rendering(c);
   vk.end(c);
   vk.submit({c});
}

// Compute writes the draw arguments. The barrier is in the first command
// buffer, the indirect draw in the second.
static void indirect(Vk &vk, const std::string &mode)
{
   VkImageView color = vk.image(COLOR, COLOR_USE, VK_IMAGE_ASPECT_COLOR_BIT);
   Vk::Gfx g;
   g.fs = "color.frag";
   g.color = COLOR;
   VkPipeline p = vk.graphics(g);
   VkPipeline cs = vk.compute("empty.comp", vk.layout({}));
   VkBuffer args = vk.buffer(256, VK_BUFFER_USAGE_INDIRECT_BUFFER_BIT | VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
   VkCommandBuffer a = vk.cmd(), b = vk.cmd();
   vk.begin(a);
   vk.bind(a, cs, VK_PIPELINE_BIND_POINT_COMPUTE);
   vk.fn<PFN_vkCmdDispatch>("vkCmdDispatch")(a, 1, 1, 1);
   VkMemoryBarrier2 mb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER_2};
   mb.srcStageMask = VK_PIPELINE_STAGE_2_COMPUTE_SHADER_BIT;
   mb.srcAccessMask = VK_ACCESS_2_SHADER_WRITE_BIT;
   mb.dstStageMask = VK_PIPELINE_STAGE_2_DRAW_INDIRECT_BIT;
   mb.dstAccessMask = VK_ACCESS_2_INDIRECT_COMMAND_READ_BIT;
   VkDependencyInfo di = {VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
   di.memoryBarrierCount = 1;
   di.pMemoryBarriers = &mb;
   if (mode != "nobarrier")
      vk.fn<PFN_vkCmdPipelineBarrier2>("vkCmdPipelineBarrier2")(a, &di);
   bool chain = mode == "suspend";
   VkCommandBuffer d = mode == "same" ? a : b;
   if (chain) {
      vk.rendering(a, color, VK_NULL_HANDLE, VK_RENDERING_SUSPENDING_BIT);
      vk.end_rendering(a);
   }
   if (d == b) {
      vk.end(a);
      vk.begin(b);
   }
   vk.rendering(d, color, VK_NULL_HANDLE, chain ? VK_RENDERING_RESUMING_BIT : 0);
   vk.bind(d, p);
   vk.fn<PFN_vkCmdDrawIndirect>("vkCmdDrawIndirect")(d, args, 0, 2, 16);
   vk.end_rendering(d);
   vk.end(d);
   if (d == b)
      vk.submit({a, b});
   else
      vk.submit({a});
}

static const VkDescriptorType SSBO = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,
                              UBO = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER,
                              DYN = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER_DYNAMIC;

// Three sets with 1, 2 and 4 storage buffers and possibly a dynamic uniform
// buffer. They are allocated in the reverse order, so the distance between
// the addresses in the command stream identifies them. `where` holds the set
// numbers, all other sets of the layout are empty.
struct Sets {
   Vk &vk;
   VkDescriptorPool pool;
   VkDescriptorSetLayout empty_layout, layouts[4];
   VkDescriptorSet empty, sets[4];

   Sets(Vk &vk) : vk(vk), pool(vk.descriptor_pool())
   {
      const uint32_t counts[] = {1, 2, 4, 1};
      VkBuffer buf = vk.buffer(4096, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT);
      empty_layout = vk.set_layout(SSBO, 0);
      empty = vk.descriptor_set(pool, empty_layout, SSBO, 0, buf);
      for (int i = 3; i >= 0; i--) {
         VkDescriptorType type = i == 3 ? DYN : SSBO;
         layouts[i] = vk.set_layout(type, counts[i]);
         sets[i] = vk.descriptor_set(pool, layouts[i], type, counts[i], buf);
      }
   }
   VkPipelineLayout layout(uint32_t count, const std::vector<uint32_t> &where)
   {
      std::vector<VkDescriptorSetLayout> l(count, empty_layout);
      for (size_t i = 0; i < where.size(); i++)
         l[where[i]] = layouts[i];
      return vk.layout(l);
   }
   void bind(VkCommandBuffer c, VkPipelineLayout l, const std::vector<uint32_t> &where,
             VkPipelineBindPoint point = VK_PIPELINE_BIND_POINT_COMPUTE)
   {
      const uint32_t offset = 256;
      for (size_t i = 0; i < where.size(); i++)
         vk.fn<PFN_vkCmdBindDescriptorSets>("vkCmdBindDescriptorSets")(
            c, point, l, where[i], 1, &sets[i], i == 3 ? 1 : 0, &offset);
   }
   void dispatch(VkCommandBuffer c, VkPipeline p, uint32_t x)
   {
      vk.bind(c, p, VK_PIPELINE_BIND_POINT_COMPUTE);
      vk.fn<PFN_vkCmdDispatch>("vkCmdDispatch")(c, x, 1, 1);
   }
};

// Two dynamic descriptors share the reserved base. The second starts at dword 16.
static void prefetch(Vk &vk)
{
   auto pool = vk.descriptor_pool();
   auto src = vk.set_layout(DYN, 1);
   auto dst = vk.set_layout(VK_DESCRIPTOR_TYPE_STORAGE_BUFFER_DYNAMIC, 1);
   auto layout = vk.layout({src, dst});
   auto buf = vk.buffer(4096, VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT | VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
   VkDescriptorSet sets[] = {
      vk.descriptor_set(pool, src, DYN, 1, buf),
      vk.descriptor_set(pool, dst, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER_DYNAMIC, 1, buf),
   };
   auto p = vk.compute("prefetch.comp", layout);
   auto c = vk.cmd();
   vk.begin(c);
   vk.bind(c, p, VK_PIPELINE_BIND_POINT_COMPUTE);
   uint32_t offsets[] = {256, 512};
   vk.fn<PFN_vkCmdBindDescriptorSets>("vkCmdBindDescriptorSets")(
      c, VK_PIPELINE_BIND_POINT_COMPUTE, layout, 0, 2, sets, 2, offsets);
   vk.fn<PFN_vkCmdDispatch>("vkCmdDispatch")(c, 1, 1, 1);
   vk.end(c);
   vk.submit({c});
}

// Separate API calls before one consumer. The input pointers go out of
// scope before the draw. Both bind points share the layout, not the values.
static void bindings(Vk &vk, const std::string &mode)
{
   auto pool = vk.descriptor_pool();
   auto src = vk.set_layout(DYN, 1);
   auto dst = vk.set_layout(VK_DESCRIPTOR_TYPE_STORAGE_BUFFER_DYNAMIC, 1);
   auto layout = vk.layout({src, dst});
   auto buf = vk.buffer(8192, VK_BUFFER_USAGE_VERTEX_BUFFER_BIT |
                              VK_BUFFER_USAGE_INDEX_BUFFER_BIT |
                              VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT | VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
   VkDescriptorSet sets[] = {
      vk.descriptor_set(pool, src, DYN, 1, buf),
      vk.descriptor_set(pool, dst, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER_DYNAMIC, 1, buf),
   };
   auto color = vk.image(COLOR, COLOR_USE, VK_IMAGE_ASPECT_COLOR_BIT);
   Vk::Gfx g;
   g.color = COLOR;
   g.layout = layout;
   g.vs = "binding.vert";
   g.fs = "sets0.frag";
   g.vertex_input = true;
   auto gfx = vk.graphics(g);
   auto comp = vk.compute("prefetch.comp", layout);
   auto c = vk.cmd();
   auto vb = vk.fn<PFN_vkCmdBindVertexBuffers2>("vkCmdBindVertexBuffers2");
   auto ds = vk.fn<PFN_vkCmdBindDescriptorSets>("vkCmdBindDescriptorSets");
   auto bind_vb = [&](uint32_t slot, VkDeviceSize offset, VkDeviceSize size, VkDeviceSize stride) {
      vb(c, slot, 1, &buf, &offset, &size, &stride);
   };
   auto bind_set = [&](VkPipelineBindPoint point, unsigned slot, uint32_t offset) {
      ds(c, point, layout, slot, 1, &sets[slot], 1, &offset);
   };
   constexpr auto G = VK_PIPELINE_BIND_POINT_GRAPHICS, C = VK_PIPELINE_BIND_POINT_COMPUTE;
   auto dispatch = vk.fn<PFN_vkCmdDispatch>("vkCmdDispatch");
   auto draw = vk.fn<PFN_vkCmdDraw>("vkCmdDraw");

   // Discard a pending table without any consumer.
   vk.begin(c);
   bind_vb(7, 64, 256, 16);
   bind_set(C, 1, 256);
   bind_set(G, 0, 512);
   vk.end(c);
   OK(vk.fn<PFN_vkResetCommandBuffer>("vkResetCommandBuffer")(c, VK_COMMAND_BUFFER_RESET_RELEASE_RESOURCES_BIT));

   vk.begin(c);
   vk.bind(c, comp, C);
   bind_set(C, 0, 1536);
   bind_set(C, 1, 1792);
   vk.rendering(c, color, VK_NULL_HANDLE);
   vk.bind(c, gfx);
   bind_vb(0, 0, 1024, 16);
   bind_set(G, 0, 0);
   bind_set(G, 1, 256);
   if (mode == "bindings") {
      bind_vb(1, 1024, 2048, 16);
      bind_vb(0, 128, 512, 16);
      bind_set(G, 0, 512);
      draw(c, 3, 1, 0, 0);
      bind_vb(0, 384, 768, 32);
      bind_set(G, 1, 768);
      draw(c, 6, 1, 0, 0);
      bind_vb(0, 384, 768, 16);
      draw(c, 9, 1, 0, 0);
      bind_vb(0, 256, 512, 16);
      bind_set(G, 0, 1280);
      vk.fn<PFN_vkCmdBindIndexBuffer>("vkCmdBindIndexBuffer")(c, buf, 4096, VK_INDEX_TYPE_UINT16);
      vk.fn<PFN_vkCmdDrawIndexed>("vkCmdDrawIndexed")(c, 12, 1, 0, 0, 0);
      vk.end_rendering(c);
      dispatch(c, 0, 1, 1);
      dispatch(c, 1, 1, 1);
      bind_set(C, 0, 2048);
      dispatch(c, 2, 1, 1);

      // A secondary owns its descriptor snapshot. Rebinding both sets in
      // the primary must leave the bytes consumed by all earlier commands intact.
      auto secondary = vk.cmd(VK_COMMAND_BUFFER_LEVEL_SECONDARY);
      VkCommandBufferInheritanceInfo inheritance = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_INHERITANCE_INFO};
      VkCommandBufferBeginInfo begin = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
      begin.pInheritanceInfo = &inheritance;
      OK(vk.fn<PFN_vkBeginCommandBuffer>("vkBeginCommandBuffer")(secondary, &begin));
      vk.bind(secondary, comp, C);
      uint32_t offsets[] = {2304, 2560};
      ds(secondary, C, layout, 0, 2, sets, 2, offsets);
      offsets[0] = 2816;
      offsets[1] = 3072;
      dispatch(secondary, 1, 1, 1);
      vk.end(secondary);
      vk.fn<PFN_vkCmdExecuteCommands>("vkCmdExecuteCommands")(c, 1, &secondary);
      vk.bind(c, comp, C);
      ds(c, C, layout, 0, 2, sets, 2, offsets);
      dispatch(c, 1, 1, 1);
      vk.end(c);
      vk.submit({c});
      return;
   }

   const bool vertex = mode == "bindings-vb" || mode == "bindings-oom-vb";
   const bool fail = mode == "bindings-oom-vb" || mode == "bindings-oom-ds";
   if (fail)
      kernel.fail_after = 0;
   uint64_t before = kernel.bytes;
   auto start = std::chrono::steady_clock::now();
   const unsigned draws = mode == "bindings-ds-long" ? 8192 : 6000;
   for (unsigned i = 0; i < draws; i++) {
      if (vertex) {
         for (unsigned j = 0; j < 8; j++)
            bind_vb(j, 256 * ((i + j) % 8), 512, 16);
      } else {
         bind_set(G, 0, 256 * (i % 4));
         bind_set(G, 1, 1024 + 256 * (i % 4));
      }
      draw(c, 3, 1, 0, 0);
      if (fail && kernel.fail_after < 0)
         break;
   }
   auto elapsed = std::chrono::steady_clock::now() - start;
   vk.end_rendering(c);
   if (fail) {
      CHECK(kernel.fail_after < 0);
      CHECK(vk.fn<PFN_vkEndCommandBuffer>("vkEndCommandBuffer")(c) == VK_ERROR_OUT_OF_DEVICE_MEMORY);
      OK(vk.fn<PFN_vkResetCommandBuffer>("vkResetCommandBuffer")(c, 0));
      vk.begin(c);
      vk.rendering(c, color, VK_NULL_HANDLE);
      vk.bind(c, gfx);
      bind_vb(0, 0, 256, 16);
      bind_set(G, 0, 0);
      bind_set(G, 1, 256);
      draw(c, 3, 1, 0, 0);
      vk.end_rendering(c);
      vk.end(c);
      vk.submit({c});
      return;
   }
   vk.end(c);
   printf("extra %llu\n", (unsigned long long)(kernel.bytes - before));
   printf("ns %llu\n", (unsigned long long)std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count());
}

// Same descriptor layouts, different slot assignments. Exercise both orders
// in the driver's in-memory shader cache, with no application cache.
static void sets_cache(Vk &vk, bool independent_first)
{
   VkPhysicalDeviceProperties props;
   vk.fn<PFN_vkGetPhysicalDeviceProperties>("vkGetPhysicalDeviceProperties")(vk.phys, &props);
   Sets s(vk);
   std::vector<VkDescriptorSetLayout> layouts(props.limits.maxBoundDescriptorSets + 1, s.empty_layout);
   layouts[0] = s.layouts[0];
   layouts[2] = s.layouts[1];
   layouts[3] = s.layouts[2];
   auto c = vk.cmd();
   vk.begin(c);
   for (bool independent : {independent_first, !independent_first}) {
      auto layout = vk.layout(layouts, independent ? VK_PIPELINE_LAYOUT_CREATE_INDEPENDENT_SETS_BIT_EXT : 0);
      auto p = vk.compute("sets023.comp", layout);
      // cffdump can redisassemble the previous shader at a pipeline
      // change. Warm the cache and submit just the second program.
      if (independent == independent_first)
         continue;
      s.bind(c, layout, {0, 2, 3});
      s.dispatch(c, p, independent ? 2 : 1);
   }
   vk.end(c);
   vk.submit({c});
}

static void sets_compute(Vk &vk)
{
   Sets s(vk);
   VkPipelineLayout small = s.layout(3, {0, 1, 2}), sparse = s.layout(12, {0, 3, 9, 4});
   VkPipeline a = vk.compute("sets012.comp", small), b = vk.compute("sets039.comp", sparse);
   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   s.bind(c, small, {0, 1, 2});
   s.dispatch(c, a, 1);
   s.bind(c, sparse, {0, 3, 9, 4});
   s.dispatch(c, b, 2);
   // Set 0 is compatible and still bound, sets 1 and 2 are not.
   s.bind(c, small, {0, 1, 2});
   s.dispatch(c, a, 3);
   vk.end(c);
   vk.submit({c});
}

// The driver copies acceleration structures with a compute pipeline of its own.
// The application's pipeline and its slots for the sets have to survive that.
static void sets_acceleration(Vk &vk)
{
   Sets s(vk);
   VkPipelineLayout sparse = s.layout(12, {0, 3, 9, 4});
   VkPipeline p = vk.compute("sets039.comp", sparse);
   VkAccelerationStructureCreateInfoKHR ci = {VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_CREATE_INFO_KHR};
   ci.buffer = vk.buffer(8192, VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR |
                               VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT);
   ci.size = 4096;
   ci.type = VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR;
   VkCopyAccelerationStructureInfoKHR copy = {VK_STRUCTURE_TYPE_COPY_ACCELERATION_STRUCTURE_INFO_KHR};
   auto create = vk.fn<PFN_vkCreateAccelerationStructureKHR>("vkCreateAccelerationStructureKHR");
   OK(create(vk.dev, &ci, nullptr, &copy.src));
   ci.offset = 4096;
   OK(create(vk.dev, &ci, nullptr, &copy.dst));
   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   s.bind(c, sparse, {0, 3, 9, 4});
   s.dispatch(c, p, 2);
   vk.fn<PFN_vkCmdCopyAccelerationStructureKHR>("vkCmdCopyAccelerationStructureKHR")(c, &copy);
   vk.fn<PFN_vkCmdDispatch>("vkCmdDispatch")(c, 3, 1, 1);
   vk.end(c);
   vk.submit({c});
}

// Slot 0 without an image, a static mask, then dynamic masks for each slot.
static void mrt(Vk &vk)
{
   VkImageView view = vk.image(COLOR, COLOR_USE, VK_IMAGE_ASPECT_COLOR_BIT);
   VkImageView depth = vk.image(DEPTH, DEPTH_USE, VK_IMAGE_ASPECT_DEPTH_BIT);
   Vk::Gfx g;
   g.fs = "mrt.frag";
   g.color = COLOR;
   g.depth = DEPTH;
   g.targets = 2;
   VkPipeline fixed = vk.graphics(g);
   g.mask_dynamic = true;
   VkPipeline dynamic = vk.graphics(g);
   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   vk.rendering(c, {VK_NULL_HANDLE, view}, depth);
   vk.bind(c, fixed);
   vk.draw(c, 3);
   vk.end_rendering(c);
   vk.rendering(c, {view, vk.image(COLOR, COLOR_USE, VK_IMAGE_ASPECT_COLOR_BIT)}, depth);
   vk.bind(c, dynamic);
   const VkColorComponentFlags masks[2][2] = {{0x1, 0x6}, {0x0, 0xf}};
   for (int i = 0; i < 2; i++) {
      vk.fn<PFN_vkCmdSetColorWriteMaskEXT>("vkCmdSetColorWriteMaskEXT")(c, 0, 2, masks[i]);
      vk.draw(c, 6 + 3 * i);
   }
   vk.end_rendering(c);
   vk.end(c);
   vk.submit({c});
}

// Consecutive passes on one large depth image: clear and write, load and
// reverse the comparison, clear again.
static void lrz(Vk &vk, bool stencil)
{
   const VkFormat format = stencil ? VK_FORMAT_D24_UNORM_S8_UINT : DEPTH;
   const VkImageAspectFlags aspect =
      VK_IMAGE_ASPECT_DEPTH_BIT | (stencil ? VK_IMAGE_ASPECT_STENCIL_BIT : 0);
   VkImageView depth = vk.image(format, DEPTH_USE, aspect, 4096, 4096);
   Vk::Gfx g;
   g.depth = format;
   g.stencil = stencil;
   VkPipeline less = vk.graphics(g);
   g.compare = VK_COMPARE_OP_GREATER;
   VkPipeline greater = vk.graphics(g);
   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   const VkPipeline p[] = {less, greater, less};
   for (int i = 0; i < 3; i++) {
      vk.rendering(c, std::vector<VkImageView>(), depth, 0, i == 1 ? -4096 : 4096, stencil);
      vk.bind(c, p[i]);
      vk.draw(c, 3 + 3 * i);
      vk.end_rendering(c);
   }
   vk.end(c);
   vk.submit({c});
}

static void memory_types(Vk &vk)
{
   printf("heaps %u\n", vk.mem.memoryHeapCount);
   VkBufferCreateInfo ci = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
   ci.size = 4096;
   ci.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
   VkBuffer b;
   OK(vk.fn<PFN_vkCreateBuffer>("vkCreateBuffer")(vk.dev, &ci, nullptr, &b));
   VkMemoryRequirements req;
   vk.fn<PFN_vkGetBufferMemoryRequirements>("vkGetBufferMemoryRequirements")(vk.dev, b, &req);
   for (uint32_t i = 0; i < vk.mem.memoryTypeCount; i++) {
      const VkMemoryPropertyFlags f = vk.mem.memoryTypes[i].propertyFlags;
      VkResult mapped = VK_ERROR_MEMORY_MAP_FAILED;
      const bool allowed = req.memoryTypeBits & (1u << i);
      if (allowed) {
         VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, nullptr, req.size, i};
         VkDeviceMemory m;
         OK(vk.fn<PFN_vkAllocateMemory>("vkAllocateMemory")(vk.dev, &ai, nullptr, &m));
         void *ptr;
         if (f & VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT) {
            mapped = vk.fn<PFN_vkMapMemory>("vkMapMemory")(vk.dev, m, 0, VK_WHOLE_SIZE, 0, &ptr);
            if (mapped == VK_SUCCESS)
               memset(ptr, 1, req.size);
         }
         vk.fn<PFN_vkFreeMemory>("vkFreeMemory")(vk.dev, m, nullptr);
      }
      printf("type %u flags %u allowed %d mapped %d\n", i, f, allowed, mapped == VK_SUCCESS);
   }
}

static void compute_shader(Vk &vk, const std::string &name)
{
   Sets s(vk);
   VkPipelineLayout l = s.layout(2, {0, 1});
   VkPipeline p = vk.compute((name + ".comp").c_str(), l);
   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   s.bind(c, l, {0, 1});
   s.dispatch(c, p, 1);
   vk.end(c);
   vk.submit({c});
   VkPhysicalDeviceProperties props;
   vk.fn<PFN_vkGetPhysicalDeviceProperties>("vkGetPhysicalDeviceProperties")(vk.phys, &props);
   printf("cache ");
   for (uint8_t b : props.pipelineCacheUUID)
      printf("%02x", b);
   printf("\n");
}

// The same with a graphics pipeline, linked from libraries if `libs`. The
// libraries only know their own set when `independent`, and the final pipeline
// gets no layout.
static void sets_graphics(Vk &vk, bool libs, bool independent, bool together = false)
{
   Sets s(vk);
   VkImageView color = vk.image(COLOR, COLOR_USE, VK_IMAGE_ASPECT_COLOR_BIT);
   const uint32_t n = independent ? 2 : 12, vs_set = independent ? 1 : 9;
   s.layouts[0] = vk.set_layout(UBO, 1);
   s.sets[0] = vk.descriptor_set(s.pool, s.layouts[0], UBO, 1, vk.buffer(4096, VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT));
   VkPipelineLayout l = s.layout(n, {0, vs_set});
   Vk::Gfx g;
   g.vs = independent ? "sets1.vert" : "sets9.vert";
   g.fs = "sets0.frag";
   g.color = COLOR;
   g.layout = l;
   VkPipeline p;
   if (libs) {
      const VkPipelineLayoutCreateFlags ind = VK_PIPELINE_LAYOUT_CREATE_INDEPENDENT_SETS_BIT_EXT;
      Vk::Gfx a = g, b = g, f;
      a.library = VK_GRAPHICS_PIPELINE_LIBRARY_VERTEX_INPUT_INTERFACE_BIT_EXT |
                  VK_GRAPHICS_PIPELINE_LIBRARY_PRE_RASTERIZATION_SHADERS_BIT_EXT;
      b.library = VK_GRAPHICS_PIPELINE_LIBRARY_FRAGMENT_SHADER_BIT_EXT;
      if (independent) {
         a.layout = vk.layout({VK_NULL_HANDLE, s.layouts[1]}, ind);
         b.layout = vk.layout({s.layouts[0], VK_NULL_HANDLE}, ind);
      }
      Vk::Gfx o = g;
      o.library = VK_GRAPHICS_PIPELINE_LIBRARY_FRAGMENT_OUTPUT_INTERFACE_BIT_EXT;
      if (independent)
         o.layout = vk.layout({}, ind);
      if (together) {
         a.library |= b.library;
         f.link = {vk.graphics(a), vk.graphics(o)};
      } else {
         f.link = {vk.graphics(b), vk.graphics(a), vk.graphics(o)};
      }
      p = vk.link(f);
   } else {
      p = vk.graphics(g);
   }
   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   s.bind(c, l, {0, vs_set}, VK_PIPELINE_BIND_POINT_GRAPHICS);
   vk.rendering(c, color, VK_NULL_HANDLE);
   vk.bind(c, p);
   vk.draw(c, 3);
   vk.end_rendering(c);
   vk.end(c);
   vk.submit({c});
}

static void sets_limit(Vk &vk)
{
   Sets s(vk);
   VkPhysicalDeviceProperties props;
   vk.fn<PFN_vkGetPhysicalDeviceProperties>("vkGetPhysicalDeviceProperties")(vk.phys, &props);
   const uint32_t max = props.limits.maxBoundDescriptorSets;
   printf("maxBoundDescriptorSets %u\n", max);
   auto create = [&](uint32_t count, uint32_t used, bool dynamic, VkPipelineLayoutCreateFlags flags = 0) {
      std::vector<VkDescriptorSetLayout> l(count, s.empty_layout);
      for (uint32_t i = 0; i < used; i++)
         l[count - 1 - i] = s.layouts[0];
      if (dynamic)
         l[0] = s.layouts[3];
      VkResult r;
      VkPipelineLayout p = vk.layout(l, flags, &r);
      if (r == VK_SUCCESS)
         vk.fn<PFN_vkDestroyPipelineLayout>("vkDestroyPipelineLayout")(vk.dev, p, nullptr);
      return r == VK_SUCCESS;
   };
   CHECK(create(0, 0, false));
   CHECK(create(max, max, false));
   CHECK(create(max, max - 1, true));
   CHECK(create(max, max, false, VK_PIPELINE_LAYOUT_CREATE_INDEPENDENT_SETS_BIT_EXT));
   // The reserved slot is free without dynamic descriptors.
   CHECK(create(max + 1, max + 1, false));
   CHECK(create(16, max, false));
   CHECK(create(16, max, true));
   CHECK(!create(max + 2, max + 2, false));
   CHECK(!create(16, max + 1, true));
   CHECK(!create(17, 0, false));
   CHECK(!create(64, 1, false));
   // Independent sets keep their numbers, so empty sets take slots as well.
   const VkPipelineLayoutCreateFlags ind = VK_PIPELINE_LAYOUT_CREATE_INDEPENDENT_SETS_BIT_EXT;
   CHECK(create(max + 1, max + 1, false, ind));
   CHECK(!create(max + 1, 1, true, ind));
   CHECK(!create(max + 2, 1, false, ind));
}

// A copy between multisampled images, which uses the 3D pipe.
static void copy_3d(Vk &vk)
{
   VkImageCreateInfo ci = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
   ci.imageType = VK_IMAGE_TYPE_2D;
   ci.format = COLOR;
   ci.extent = {256, 256, 1};
   ci.mipLevels = ci.arrayLayers = 1;
   ci.samples = VK_SAMPLE_COUNT_4_BIT;
   ci.usage = COLOR_USE | VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
   VkImage src = vk.bound_image(ci), dst = vk.bound_image(ci);
   VkImageCopy region = {};
   region.srcSubresource = region.dstSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
   region.extent = ci.extent;
   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   vk.fn<PFN_vkCmdCopyImage>("vkCmdCopyImage")(c, src, VK_IMAGE_LAYOUT_GENERAL, dst,
                                               VK_IMAGE_LAYOUT_GENERAL, 1, &region);
   vk.end(c);
   vk.submit({c});
}

// Offsets for a set whose layout is VK_NULL_HANDLE in an independent layout.
static void null_set_layout(Vk &vk)
{
   const VkDescriptorSetLayoutCreateFlags flag = VK_DESCRIPTOR_SET_LAYOUT_CREATE_DESCRIPTOR_BUFFER_BIT_EXT;
   auto set = vk.set_layout(SSBO, 1, flag);
   auto layout = vk.layout({set, VK_NULL_HANDLE}, VK_PIPELINE_LAYOUT_CREATE_INDEPENDENT_SETS_BIT_EXT);
   auto c = vk.cmd();
   vk.begin(c);
   VkDescriptorBufferBindingInfoEXT info = {VK_STRUCTURE_TYPE_DESCRIPTOR_BUFFER_BINDING_INFO_EXT};
   info.address = 0x100000;
   info.usage = VK_BUFFER_USAGE_RESOURCE_DESCRIPTOR_BUFFER_BIT_EXT;
   vk.fn<PFN_vkCmdBindDescriptorBuffersEXT>("vkCmdBindDescriptorBuffersEXT")(c, 1, &info);
   const uint32_t buffers[] = {0, 0};
   const VkDeviceSize offsets[] = {0, 256};
   vk.fn<PFN_vkCmdSetDescriptorBufferOffsetsEXT>("vkCmdSetDescriptorBufferOffsetsEXT")(
      c, VK_PIPELINE_BIND_POINT_GRAPHICS, layout, 0, 2, buffers, offsets);
   vk.end(c);
}

// Texture descriptor of a compressed NV12 image, as video decoders export it.
static void nv12(Vk &vk)
{
   const VkFormat format = VK_FORMAT_G8_B8R8_2PLANE_420_UNORM;
   const uint64_t compressed = 0x0500000000000001ull; // DRM_FORMAT_MOD_QCOM_COMPRESSED
   VkImageDrmFormatModifierListCreateInfoEXT list =
      {VK_STRUCTURE_TYPE_IMAGE_DRM_FORMAT_MODIFIER_LIST_CREATE_INFO_EXT};
   list.drmFormatModifierCount = 1;
   list.pDrmFormatModifiers = &compressed;
   VkImageCreateInfo ci = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, &list};
   ci.imageType = VK_IMAGE_TYPE_2D;
   ci.format = format;
   ci.extent = {1920, 1080, 1};
   ci.mipLevels = ci.arrayLayers = 1;
   ci.samples = VK_SAMPLE_COUNT_1_BIT;
   ci.tiling = VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT;
   ci.usage = VK_IMAGE_USAGE_SAMPLED_BIT;
   VkImage img = vk.bound_image(ci);
   VkSubresourceLayout meta;
   VkImageSubresource plane = {VK_IMAGE_ASPECT_MEMORY_PLANE_0_BIT_EXT, 0, 0};
   vk.fn<PFN_vkGetImageSubresourceLayout>("vkGetImageSubresourceLayout")(vk.dev, img, &plane, &meta);

   VkSamplerYcbcrConversionCreateInfo yi = {VK_STRUCTURE_TYPE_SAMPLER_YCBCR_CONVERSION_CREATE_INFO};
   yi.format = format;
   yi.ycbcrModel = VK_SAMPLER_YCBCR_MODEL_CONVERSION_YCBCR_709;
   VkSamplerYcbcrConversionInfo conversion = {VK_STRUCTURE_TYPE_SAMPLER_YCBCR_CONVERSION_INFO};
   OK(vk.fn<PFN_vkCreateSamplerYcbcrConversion>("vkCreateSamplerYcbcrConversion")(
      vk.dev, &yi, nullptr, &conversion.conversion));
   VkImageViewCreateInfo vi = {VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO, &conversion};
   vi.image = img;
   vi.viewType = VK_IMAGE_VIEW_TYPE_2D;
   vi.format = format;
   vi.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
   VkDescriptorImageInfo image = {VK_NULL_HANDLE, VK_NULL_HANDLE, VK_IMAGE_LAYOUT_GENERAL};
   OK(vk.fn<PFN_vkCreateImageView>("vkCreateImageView")(vk.dev, &vi, nullptr, &image.imageView));
   VkDescriptorGetInfoEXT get = {VK_STRUCTURE_TYPE_DESCRIPTOR_GET_INFO_EXT};
   get.type = VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE;
   get.data.pSampledImage = &image;
   uint32_t words[16] = {};
   vk.fn<PFN_vkGetDescriptorEXT>("vkGetDescriptorEXT")(vk.dev, &get, sizeof(words), words);
   printf("pitch %llu\n", (unsigned long long)meta.rowPitch);
   printf("descriptor");
   for (uint32_t w : words)
      printf(" %08x", w);
   printf("\n");
}

// A render target with views of two formats.
static void mutable_formats(Vk &vk, VkFormat second)
{
   VkImageView color = vk.image(COLOR, COLOR_USE | VK_IMAGE_USAGE_SAMPLED_BIT,
                                VK_IMAGE_ASPECT_COLOR_BIT, 256, 256, {COLOR, second});
   Vk::Gfx g;
   g.fs = "color.frag";
   g.color = COLOR;
   VkPipeline p = vk.graphics(g);
   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   vk.rendering(c, color, VK_NULL_HANDLE);
   vk.bind(c, p);
   vk.draw(c, 3);
   vk.end_rendering(c);
   vk.end(c);
   vk.submit({c});
}

// Requests which cannot fit are refused before they reach the kernel.
static void limits(Vk &vk)
{
   const uint64_t before = kernel.attempts;
   VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
   ai.allocationSize = vk.mem.memoryHeaps[0].size + (1 << 20);
   VkDeviceMemory m;
   VkResult r = vk.fn<PFN_vkAllocateMemory>("vkAllocateMemory")(vk.dev, &ai, nullptr, &m);
   CHECK(r == VK_ERROR_OUT_OF_DEVICE_MEMORY);
   printf("kernel allocations %llu\n", (unsigned long long)(kernel.attempts - before));
   VkImageCreateInfo ci = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
   ci.imageType = VK_IMAGE_TYPE_2D;
   ci.format = VK_FORMAT_R32G32B32A32_SFLOAT;
   ci.extent = {16384, 16384, 1};
   ci.mipLevels = 1;
   ci.arrayLayers = 2048;
   ci.samples = VK_SAMPLE_COUNT_1_BIT;
   ci.usage = VK_IMAGE_USAGE_SAMPLED_BIT;
   VkImage img;
   r = vk.fn<PFN_vkCreateImage>("vkCreateImage")(vk.dev, &ci, nullptr, &img);
   printf("image %d\n", r);
}

// A vertex and a fragment shader with one uniform buffer and one texture.
static void shader_pair(Vk &vk, const std::string &vs, const std::string &fs)
{
   const VkDescriptorType TEX = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
   auto layout = vk.layout({vk.set_layout(UBO, 1), vk.set_layout(TEX, 1)});
   VkDescriptorPoolSize sizes[] = {{UBO, 1}, {TEX, 1}};
   VkDescriptorPoolCreateInfo pi = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
   pi.maxSets = 2;
   pi.poolSizeCount = 2;
   pi.pPoolSizes = sizes;
   VkDescriptorPool pool;
   OK(vk.fn<PFN_vkCreateDescriptorPool>("vkCreateDescriptorPool")(vk.dev, &pi, nullptr, &pool));
   VkBuffer buf = vk.buffer(65536, VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT);
   VkDescriptorSet sets[] = {vk.descriptor_set(pool, vk.set_layout(UBO, 1), UBO, 1, buf),
                             vk.descriptor_set(pool, vk.set_layout(TEX, 1), TEX, 0, buf)};
   VkSamplerCreateInfo si = {VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO};
   VkDescriptorImageInfo image = {};
   OK(vk.fn<PFN_vkCreateSampler>("vkCreateSampler")(vk.dev, &si, nullptr, &image.sampler));
   image.imageView = vk.image(COLOR, VK_IMAGE_USAGE_SAMPLED_BIT, VK_IMAGE_ASPECT_COLOR_BIT);
   image.imageLayout = VK_IMAGE_LAYOUT_GENERAL;
   VkWriteDescriptorSet w = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
   w.dstSet = sets[1];
   w.descriptorCount = 1;
   w.descriptorType = TEX;
   w.pImageInfo = &image;
   vk.fn<PFN_vkUpdateDescriptorSets>("vkUpdateDescriptorSets")(vk.dev, 1, &w, 0, nullptr);
   VkImageView color = vk.image(COLOR, COLOR_USE, VK_IMAGE_ASPECT_COLOR_BIT);
   Vk::Gfx g;
   g.vs = vs.c_str();
   g.fs = fs.c_str();
   g.color = COLOR;
   g.layout = layout;
   VkPipeline p = vk.graphics(g);
   VkCommandBuffer c = vk.cmd();
   vk.begin(c);
   vk.fn<PFN_vkCmdBindDescriptorSets>("vkCmdBindDescriptorSets")(
      c, VK_PIPELINE_BIND_POINT_GRAPHICS, layout, 0, 2, sets, 0, nullptr);
   vk.rendering(c, color, VK_NULL_HANDLE);
   vk.bind(c, p);
   vk.draw(c, 3);
   vk.end_rendering(c);
   vk.end(c);
   vk.submit({c});
}

// Record `draws` draws. Returns the result of vkEndCommandBuffer.
static VkResult record(Vk &vk, VkCommandBuffer c, VkPipeline p, VkImageView color, int draws)
{
   vk.begin(c);
   vk.rendering(c, color, VK_NULL_HANDLE);
   vk.bind(c, p);
   for (int i = 0; i < draws; i++) {
      const float constants[4] = {i / 1000.0f, 0, 0, 0};
      vk.fn<PFN_vkCmdSetBlendConstants>("vkCmdSetBlendConstants")(c, constants);
      vk.draw(c, 3);
   }
   vk.end_rendering(c);
   return vk.fn<PFN_vkEndCommandBuffer>("vkEndCommandBuffer")(c);
}

// One heavy recording, followed by many small ones.
static void reclaim(Vk &vk)
{
   VkImageView color = vk.image(COLOR, COLOR_USE, VK_IMAGE_ASPECT_COLOR_BIT);
   Vk::Gfx g;
   g.fs = "color.frag";
   g.color = COLOR;
   g.blend = true;
   VkPipeline p = vk.graphics(g);
   auto reset = vk.fn<PFN_vkResetCommandBuffer>("vkResetCommandBuffer");
   const int heavy = 40000;
   std::vector<VkCommandBuffer> c;
   auto all = [&](int draws, VkCommandBufferResetFlags flags = 0) {
      for (VkCommandBuffer x : c) {
         OK(reset(x, flags));
         OK(record(vk, x, p, color, draws));
      }
      vk.submit(c);
   };
   for (int i = 0; i < 3; i++)
      c.push_back(vk.cmd());

   all(1);
   printf("small %llu\n", (unsigned long long)kernel.bytes);
   all(heavy);
   printf("heavy %llu\n", (unsigned long long)kernel.bytes);
   for (int i = 0; i < 40; i++)
      all(1);
   printf("after %llu\n", (unsigned long long)kernel.bytes);

   // A heavy recording in every 8 keeps its largest BO.
   for (int i = 0; i < 16; i++)
      all(i % 8 ? 1 : heavy);
   uint64_t n = kernel.allocations;
   for (int i = 0; i < 80; i++)
      all(i % 8 ? 1 : heavy / 4);
   printf("alternating %llu\n", (unsigned long long)(kernel.allocations - n));
   n = kernel.allocations;
   for (int i = 0; i < 80; i++)
      all(heavy / 4);
   printf("steady %llu\n", (unsigned long long)(kernel.allocations - n));

   // An explicit release does not wait.
   all(heavy);
   all(1);
   all(1, VK_COMMAND_BUFFER_RESET_RELEASE_RESOURCES_BIT);
   all(1);
   printf("release %llu\n", (unsigned long long)kernel.bytes);

   // Fail each allocation of a growing recording once, then record again.
   int failures = 0;
   for (int i = 0;; i++) {
      for (int k = 0; k < 40; k++)
         all(1);
      OK(reset(c[0], 0));
      kernel.fail_after = i;
      VkResult r = record(vk, c[0], p, color, heavy);
      const bool hit = kernel.fail_after < 0;
      kernel.fail_after = -1;
      CHECK(r == (hit ? VK_ERROR_OUT_OF_DEVICE_MEMORY : VK_SUCCESS));
      if (!hit)
         break;
      failures++;
      // The failed recording says nothing about the size, and the next one works.
      OK(reset(c[0], 0));
      OK(record(vk, c[0], p, color, heavy));
      vk.submit({c[0]});
   }
   printf("failures %d\n", failures);
   for (int i = 0; i < 40; i++)
      all(1);
   printf("final %llu\n", (unsigned long long)kernel.bytes);
}

// A vertex input library has no shaders. Its command stream still needs
// a BO. Exhaust any space remaining in the existing pipeline suballocator.
static void library_oom(Vk &vk, bool host)
{
   VkPipelineVertexInputStateCreateInfo vi = {VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
   VkPipelineInputAssemblyStateCreateInfo ia = {VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO};
   ia.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
   VkGraphicsPipelineLibraryCreateInfoEXT lib = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_LIBRARY_CREATE_INFO_EXT};
   lib.flags = VK_GRAPHICS_PIPELINE_LIBRARY_VERTEX_INPUT_INTERFACE_BIT_EXT;
   VkGraphicsPipelineCreateInfo ci = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO, &lib};
   ci.flags = VK_PIPELINE_CREATE_LIBRARY_BIT_KHR;
   ci.pVertexInputState = &vi;
   ci.pInputAssemblyState = &ia;
   auto create = vk.fn<PFN_vkCreateGraphicsPipelines>("vkCreateGraphicsPipelines");
   auto destroy = vk.fn<PFN_vkDestroyPipeline>("vkDestroyPipeline");
   struct Counts { int left, live; } counts = {};
   VkAllocationCallbacks alloc = {};
   alloc.pUserData = &counts;
   alloc.pfnAllocation = [](void *data, size_t size, size_t align, VkSystemAllocationScope) -> void * {
      auto &n = *static_cast<Counts *>(data);
      if (!n.left--)
         return nullptr;
      void *p;
      CHECK(posix_memalign(&p, align < sizeof(void *) ? sizeof(void *) : align, size) == 0);
      n.live++;
      return p;
   };
   alloc.pfnReallocation = [](void *, void *, size_t, size_t, VkSystemAllocationScope) -> void * {
      CHECK(!"unexpected pipeline reallocation");
      return nullptr;
   };
   alloc.pfnFree = [](void *data, void *p) {
      if (p) {
         static_cast<Counts *>(data)->live--;
         free(p);
      }
   };

   VkPipeline p;
   if (host) {
      for (int i = 0; i < 16; i++) {
         counts.left = i;
         auto r = create(vk.dev, VK_NULL_HANDLE, 1, &ci, &alloc, &p);
         if (r == VK_SUCCESS) {
            destroy(vk.dev, p, &alloc);
            CHECK(i >= 2 && counts.live == 0);
            return;
         }
         CHECK(r == VK_ERROR_OUT_OF_HOST_MEMORY && !p);
         if (counts.live)
            fprintf(stderr, "allocation %d leaked %d objects\n", i, counts.live);
         CHECK(counts.live == 0);
      }
      CHECK(!"host allocation test did not recover");
   } else {
      kernel.fail_after = 0;
      std::vector<VkPipeline> live;
      while (live.size() < 256) {
         auto r = create(vk.dev, VK_NULL_HANDLE, 1, &ci, nullptr, &p);
         if (kernel.fail_after < 0) {
            CHECK(r == VK_ERROR_OUT_OF_DEVICE_MEMORY && !p);
            break;
         }
         CHECK(r == VK_SUCCESS);
         live.push_back(p);
      }
      CHECK(kernel.fail_after < 0);
      for (auto q : live)
         destroy(vk.dev, q, nullptr);
      OK(create(vk.dev, VK_NULL_HANDLE, 1, &ci, nullptr, &p));
      printf("pipeline block %llu\n", (unsigned long long)kernel.last);
      destroy(vk.dev, p, nullptr);
   }
}

// The extensions without which DXVK 3.2.1 (dxvk_device_info.cpp) or
// VKD3D-Proton (vkd3d_init_device_caps) refuses the adapter. Enumeration and
// device creation filter the list separately, so check both.
static void translation_layers(Vk &vk)
{
   auto enumerate = vk.fn<PFN_vkEnumerateDeviceExtensionProperties>("vkEnumerateDeviceExtensionProperties");
   uint32_t n = 0;
   OK(enumerate(vk.phys, nullptr, &n, nullptr));
   std::vector<VkExtensionProperties> extensions(n);
   OK(enumerate(vk.phys, nullptr, &n, extensions.data()));
   for (const auto &e : extensions)
      printf("extension %s\n", e.extensionName);
   fflush(stdout);

   const char *required[] = {
      "VK_KHR_load_store_op_none", "VK_KHR_maintenance5", "VK_KHR_maintenance6",
      "VK_KHR_push_descriptor", "VK_EXT_depth_clip_enable", "VK_EXT_robustness2",
      "VK_EXT_transform_feedback", "VK_EXT_vertex_attribute_divisor",
   };
   VkPhysicalDeviceMaintenance5FeaturesKHR m5 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MAINTENANCE_5_FEATURES_KHR};
   VkPhysicalDeviceMaintenance6FeaturesKHR m6 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MAINTENANCE_6_FEATURES_KHR, &m5};
   VkPhysicalDeviceRobustness2FeaturesEXT r2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ROBUSTNESS_2_FEATURES_EXT, &m6};
   VkPhysicalDeviceFeatures2 f2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &r2};
   vk.fn<PFN_vkGetPhysicalDeviceFeatures2>("vkGetPhysicalDeviceFeatures2")(vk.phys, &f2);
   CHECK(m5.maintenance5 && m6.maintenance6);
   CHECK(r2.robustBufferAccess2 && r2.robustImageAccess2 && r2.nullDescriptor);
   float prio = 1;
   VkDeviceQueueCreateInfo q = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
   q.queueCount = 1;
   q.pQueuePriorities = &prio;
   VkDeviceCreateInfo ci = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, &f2};
   ci.queueCreateInfoCount = 1;
   ci.pQueueCreateInfos = &q;
   ci.enabledExtensionCount = sizeof(required) / sizeof(*required);
   ci.ppEnabledExtensionNames = required;
   VkDevice dev;
   OK(vk.fn<PFN_vkCreateDevice>("vkCreateDevice")(vk.phys, &ci, nullptr, &dev));
   vk.fn<PFN_vkDestroyDevice>("vkDestroyDevice")(dev, nullptr);
}

// The Winlator Ludashi 5.0 presentation layer asks for a SYNC_FD export on every
// semaphore. DXVK gives up if its timeline semaphores can't be created.
// github.com/StevenMXZ/Winlator-Ludashi/issues/745
static void timeline_export(Vk &vk)
{
   VkPhysicalDeviceVulkan12Features f12 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
   f12.timelineSemaphore = VK_TRUE;
   const char *extension = "VK_KHR_external_semaphore_fd";
   float prio = 1;
   VkDeviceQueueCreateInfo q = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
   q.queueCount = 1;
   q.pQueuePriorities = &prio;
   VkDeviceCreateInfo ci = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, &f12};
   ci.queueCreateInfoCount = 1;
   ci.pQueueCreateInfos = &q;
   ci.enabledExtensionCount = 1;
   ci.ppEnabledExtensionNames = &extension;
   VkDevice dev;
   OK(vk.fn<PFN_vkCreateDevice>("vkCreateDevice")(vk.phys, &ci, nullptr, &dev));
   auto create_semaphore = vk.fn<PFN_vkCreateSemaphore>("vkCreateSemaphore");
   auto destroy = vk.fn<PFN_vkDestroySemaphore>("vkDestroySemaphore");
   auto create = [&](VkSemaphoreType type, VkExternalSemaphoreHandleTypeFlags handles, VkSemaphore *s) {
      VkExportSemaphoreCreateInfo e = {VK_STRUCTURE_TYPE_EXPORT_SEMAPHORE_CREATE_INFO, nullptr, handles};
      VkSemaphoreTypeCreateInfo t = {VK_STRUCTURE_TYPE_SEMAPHORE_TYPE_CREATE_INFO, &e, type, 0};
      VkSemaphoreCreateInfo sci = {VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO, &t};
      return create_semaphore(dev, &sci, nullptr, s);
   };
   VkSemaphore s;
   OK(create(VK_SEMAPHORE_TYPE_TIMELINE, VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT, &s));
   // The handle itself still can't be had.
   int fd = -1;
   VkSemaphoreGetFdInfoKHR gi = {VK_STRUCTURE_TYPE_SEMAPHORE_GET_FD_INFO_KHR, nullptr, s,
                                 VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT};
   CHECK(vk.fn<PFN_vkGetSemaphoreFdKHR>("vkGetSemaphoreFdKHR")(dev, &gi, &fd) == VK_ERROR_INVALID_EXTERNAL_HANDLE);
   destroy(dev, s, nullptr);
   OK(create(VK_SEMAPHORE_TYPE_BINARY, VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT, &s));
   destroy(dev, s, nullptr);
   // Other handles that don't exist are refused as before.
   for (auto type : {VK_SEMAPHORE_TYPE_BINARY, VK_SEMAPHORE_TYPE_TIMELINE})
      CHECK(create(type, VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_OPAQUE_WIN32_BIT, &s) == VK_ERROR_INVALID_EXTERNAL_HANDLE);
   vk.fn<PFN_vkDestroyDevice>("vkDestroyDevice")(dev, nullptr);
}

int main(int argc, char **argv)
{
   CHECK(argc == 4);
   std::string s = argv[3];
   Vk vk(argv[1], argv[2], s == "null-set-layout" || s == "nv12",
         s == "sets-acceleration");
   if (s.rfind("blend-", 0) == 0)
      blend_constants(vk, s.substr(6));
   else if (s.rfind("indirect-", 0) == 0)
      indirect(vk, s.substr(9));
   else if (s == "sets-compute")
      sets_compute(vk);
   else if (s == "sets-acceleration")
      sets_acceleration(vk);
   else if (s == "reclaim")
      reclaim(vk);
   else if (s == "mrt")
      mrt(vk);
   else if (s == "lrz" || s == "lrz-stencil")
      lrz(vk, s != "lrz");
   else if (s == "memory")
      memory_types(vk);
   else if (s.rfind("wrap", 0) == 0)
      compute_shader(vk, s);
   else if (s == "sets-graphics")
      sets_graphics(vk, false, false);
   else if (s == "sets-library")
      sets_graphics(vk, true, false);
   else if (s == "sets-independent")
      sets_graphics(vk, true, true);
   else if (s == "sets-combined")
      sets_graphics(vk, true, false, true);
   else if (s == "sets-cache" || s == "sets-cache-reverse")
      sets_cache(vk, s == "sets-cache-reverse");
   else if (s == "library-device" || s == "library-host")
      library_oom(vk, s == "library-host");
   else if (s == "bindings" || s == "bindings-vb" || s == "bindings-ds" ||
            s == "bindings-oom-vb" || s == "bindings-oom-ds" || s == "bindings-ds-long")
      bindings(vk, s);
   else if (s == "translation-layers")
      translation_layers(vk);
   else if (s == "timeline-export")
      timeline_export(vk);
   else if (s == "prefetch")
      prefetch(vk);
   else if (s == "copy-3d")
      copy_3d(vk);
   else if (s == "null-set-layout")
      null_set_layout(vk);
   else if (s == "nv12")
      nv12(vk);
   else if (s == "mutable-int" || s == "mutable-srgb")
      mutable_formats(vk, s == "mutable-int" ? VK_FORMAT_R8G8B8A8_UINT : VK_FORMAT_R8G8B8A8_SRGB);
   else if (s == "limits")
      limits(vk);
   else if (s.rfind("quirk-", 0) == 0)
      shader_pair(vk, s + ".vert", "quirk.frag");
   else if (s == "sets-limit")
      sets_limit(vk);
   else
      CHECK(!"unknown scenario");
   printf("%s ok\n", s.c_str());
   fflush(stdout);
   _Exit(0);
}
