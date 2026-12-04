//
//  WindFoundationSDK.h
//  WindFoundation
//
//  Created by Codi on 2022/11/22.
//

#import <Foundation/Foundation.h>

@protocol WFFCustomDevProtocol;

/// Current WindFoundation SDK version. This is the single source of truth for releases.
FOUNDATION_EXPORT NSString * const SIGMOB_COMMON_SDK_VER;

@interface WindFoundationSDK : NSObject

@property (nonatomic, weak) id<WFFCustomDevProtocol> customDevDelegate;

+ (instancetype)sharedInstance;

@end
