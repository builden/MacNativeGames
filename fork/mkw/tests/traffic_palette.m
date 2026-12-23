#import <Metal/Metal.h>
#include <assert.h>
#include "../third_party/d2r_gfx/gfx/nvn/mkw_traffic_palette.h"

int main(void) {
    @autoreleasepool {
        NSString *source = @"#include <metal_stdlib>\nusing namespace metal;\n"
            "template<typename T, size_t N> struct spvUnsafeArray { T data[N];"
            "    device T& operator[](size_t i) device { return data[i]; } };\n"
            "kernel void main0(device uint *out [[buffer(0)]],"
            " uint3 gl_WorkGroupID [[threadgroup_position_in_grid]], uint3 lid [[thread_position_in_threadgroup]]) {\n"
            "    threadgroup spvUnsafeArray<uint, 12288> _42;\n"
            "    uint frame = gl_WorkGroupID.x * 64 + lid.x; if (frame >= 121) return;\n"
            "    uint start = frame * 36;\n"
            "    for (uint j = 0; j < 36; ++j) _42[start + j] = start + j + 1;\n"
            "    for (uint j = 0; j < 36; ++j) out[start + j] = _42[start + (35 - j)];\n"
            "}\n";
        assert(!mkw_traffic_palette_msl([source stringByReplacingOccurrencesOfString:@"12288" withString:@"1024"]));
        NSString *patched = mkw_traffic_palette_msl(source);
        assert(patched);
        id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        NSError *error = nil;
        id<MTLLibrary> library = [device newLibraryWithSource:patched options:nil error:&error];
        if (!library) NSLog(@"%@", error);
        assert(library);
        id<MTLComputePipelineState> pipeline =
            [device newComputePipelineStateWithFunction:[library newFunctionWithName:@"main0"] error:&error];
        if (!pipeline) NSLog(@"%@", error);
        assert(pipeline && pipeline.staticThreadgroupMemoryLength == 0);

        id<MTLBuffer> scratch = [device newBufferWithLength:MKW_TRAFFIC_PALETTE_BYTES options:MTLResourceStorageModePrivate];
        id<MTLBuffer> output = [device newBufferWithLength:121 * 36 * sizeof(uint32_t) options:MTLResourceStorageModeShared];
        id<MTLCommandBuffer> command = [[device newCommandQueue] commandBuffer];
        id<MTLComputeCommandEncoder> encoder = [command computeCommandEncoder];
        [encoder setComputePipelineState:pipeline];
        [encoder setBuffer:output offset:0 atIndex:0];
        [encoder setBuffer:scratch offset:0 atIndex:MKW_TRAFFIC_PALETTE_BUFFER];
        [encoder dispatchThreadgroups:MTLSizeMake(2, 1, 1) threadsPerThreadgroup:MTLSizeMake(64, 1, 1)];
        [encoder endEncoding];
        [command commit];
        [command waitUntilCompleted];
        assert(command.status == MTLCommandBufferStatusCompleted);
        const uint32_t *words = output.contents;
        for (unsigned i = 0; i < 121 * 36; i++) assert(words[i] == (i / 36 + 1) * 36 - i % 36);
        puts("MKW Metal traffic palette scratch passed");
    }
}
