#pragma once
#import <Foundation/Foundation.h>

#define MKW_TRAFFIC_PALETTE_BYTES 49152u
#define MKW_TRAFFIC_PALETTE_BUFFER 1

static inline BOOL mkw_traffic_palette_shader(NSString *key) {
    return [key hasPrefix:@"2a89b6d4df731b8d96cbb40c676520542c452894bea4964b82f2a834e4bf84a5"] ||
           [key hasPrefix:@"e2a5bd13907993e37a1213d992c48f475431216d7009f1d35500797fcdff0d52"];
}

/* Each invocation owns a disjoint interval of the palette scratch indexed by global X, without inter-thread reads. */
static inline NSString *mkw_traffic_palette_msl(NSString *src) {
    if (!src || [src containsString:@"threadgroup_barrier"] || [src containsString:@"simdgroup_barrier"] ||
        [src containsString:@"[[buffer(1)]]"]) return nil;
    NSString *entry = @"kernel void main0(";
    NSRange start = [src rangeOfString:entry];
    if (start.location == NSNotFound || ![src containsString:@"gl_WorkGroupID [[threadgroup_position_in_grid]]"]) return nil;
    NSRegularExpression *array = [NSRegularExpression
        regularExpressionWithPattern:@"threadgroup (spvUnsafeArray<uint, 12288>) (_[0-9]+);"
        options:0 error:nil];
    NSRange body = NSMakeRange(NSMaxRange(start), src.length - NSMaxRange(start));
    NSArray<NSTextCheckingResult *> *matches = [array matchesInString:src options:0 range:body];
    if (matches.count != 1) return nil;
    NSTextCheckingResult *match = matches.firstObject;
    NSString *arg = [NSString stringWithFormat:@"device %@ &%@ [[buffer(%d)]], ",
        [src substringWithRange:[match rangeAtIndex:1]],
        [src substringWithRange:[match rangeAtIndex:2]], MKW_TRAFFIC_PALETTE_BUFFER];
    src = [src stringByReplacingCharactersInRange:match.range withString:@"if (any(gl_WorkGroupID.yz != uint2(0))) return;"];
    return [src stringByReplacingCharactersInRange:NSMakeRange(NSMaxRange(start), 0) withString:arg];
}
