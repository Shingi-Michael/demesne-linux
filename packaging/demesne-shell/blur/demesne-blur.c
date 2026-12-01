/* Background blur for the composer and cards (ext-background-effect-v1).
 *
 * GTK has no API for the compositor's blur, so the composer hands us its
 * wl_display and each layer surface's wl_surface (from GdkWayland) and the
 * rectangles to blur. We bind the protocol on a private event queue, so GTK's
 * own queue is never touched. Rounded corners are a union of thin rectangles.
 * COSMIC (cosmic-comp 1.12) implements the protocol; elsewhere this is a no-op.
 */
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <wayland-client.h>
#include "ext-background-effect-v1-client-protocol.h"

static struct wl_event_queue *queue;
static struct wl_compositor *compositor;
static struct ext_background_effect_manager_v1 *manager;
static uint32_t capabilities;

static void manager_capabilities(void *data, struct ext_background_effect_manager_v1 *m, uint32_t flags) {
    (void)data; (void)m;
    capabilities = flags;
}

static const struct ext_background_effect_manager_v1_listener manager_listener = { manager_capabilities };

static void global(void *data, struct wl_registry *registry, uint32_t name,
                   const char *interface, uint32_t version) {
    (void)data;
    if (strcmp(interface, wl_compositor_interface.name) == 0)
        compositor = wl_registry_bind(registry, name, &wl_compositor_interface, version < 4 ? version : 4);
    else if (strcmp(interface, ext_background_effect_manager_v1_interface.name) == 0)
    {
        manager = wl_registry_bind(registry, name, &ext_background_effect_manager_v1_interface, 1);
        ext_background_effect_manager_v1_add_listener(manager, &manager_listener, NULL);
    }
}

static void global_remove(void *data, struct wl_registry *registry, uint32_t name) {
    (void)data; (void)registry; (void)name;
}

static const struct wl_registry_listener registry_listener = { global, global_remove };

/* 1 when the compositor can blur. */
int demesne_blur_init(struct wl_display *display) {
    if (manager)
        return compositor && (capabilities & EXT_BACKGROUND_EFFECT_MANAGER_V1_CAPABILITY_BLUR);
    if (!display)
        return 0;
    queue = wl_display_create_queue(display);
    struct wl_display *wrapper = wl_proxy_create_wrapper(display);
    wl_proxy_set_queue((struct wl_proxy *)wrapper, queue);
    struct wl_registry *registry = wl_display_get_registry(wrapper);
    wl_proxy_wrapper_destroy(wrapper);
    wl_registry_add_listener(registry, &registry_listener, NULL);
    wl_display_roundtrip_queue(display, queue);   /* globals */
    wl_display_roundtrip_queue(display, queue);   /* the manager's capabilities */
    wl_registry_destroy(registry);
    return manager && compositor && (capabilities & EXT_BACKGROUND_EFFECT_MANAGER_V1_CAPABILITY_BLUR);
}

void *demesne_blur_surface(struct wl_surface *surface) {
    if (!manager || !surface)
        return NULL;
    return ext_background_effect_manager_v1_get_background_effect(manager, surface);
}

/* Blur these rounded rectangles: rects is n × (x, y, width, height, radius).
 * The region applies with the surface's next commit (GTK's next frame). */
void demesne_blur_set(void *effect, const int *rects, int n) {
    if (!effect || !compositor)
        return;
    struct wl_region *region = wl_compositor_create_region(compositor);
    for (int i = 0; i < n; i++) {
        int x = rects[i * 5], y = rects[i * 5 + 1], w = rects[i * 5 + 2], h = rects[i * 5 + 3];
        int r = rects[i * 5 + 4];
        if (r * 2 > w) r = w / 2;
        if (r * 2 > h) r = h / 2;
        if (h - 2 * r > 0)
            wl_region_add(region, x, y + r, w, h - 2 * r);
        for (int row = 0; row < r; row++) {
            double dy = r - row - 0.5;
            int inset = (int)ceil(r - sqrt((double)r * r - dy * dy));
            wl_region_add(region, x + inset, y + row, w - 2 * inset, 1);
            wl_region_add(region, x + inset, y + h - 1 - row, w - 2 * inset, 1);
        }
    }
    ext_background_effect_surface_v1_set_blur_region(effect, region);
    wl_region_destroy(region);
}

/* Release a surface's effect. Call it before the wl_surface goes away (GTK
 * destroys it when the window hides); a surface can only ever have one. */
void demesne_blur_release(void *effect) {
    if (effect)
        ext_background_effect_surface_v1_destroy(effect);
}
