import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useConfirm } from "@/components/ui/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import {
  api,
  apiErrorMessage,
  type Category,
  type Envelope,
  type ProductDetail,
  type ProductImage,
  type ProductSummary,
} from "@/lib/api";
import { formatINR } from "@/lib/format";
import { AdminCategoriesManager } from "@/pages/admin/AdminCategoriesManager";

interface Draft {
  name: string;
  sku: string;
  category: string;
  price: string;
  discount_price: string;
  stock_quantity: string;
  short_description: string;
  description: string;
  is_active: boolean;
  is_featured: boolean;
  is_ujjain_special: boolean;
}

const EMPTY: Draft = {
  name: "",
  sku: "",
  category: "",
  price: "",
  discount_price: "",
  stock_quantity: "0",
  short_description: "",
  description: "",
  is_active: true,
  is_featured: false,
  is_ujjain_special: false,
};

export function AdminProductsPage() {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [page, setPage] = useState(1);
  const [searchDraft, setSearchDraft] = useState("");
  const [search, setSearch] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editingSlug, setEditingSlug] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [loadingEdit, setLoadingEdit] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [images, setImages] = useState<ProductImage[]>([]);
  // Files chosen on the new-product form; they upload after the product exists.
  const [createFiles, setCreateFiles] = useState<File[]>([]);
  const [createPreviews, setCreatePreviews] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);
  const [imageError, setImageError] = useState<string | null>(null);

  const categories = useQuery({
    queryKey: ["categories", "admin"],
    queryFn: async () => {
      const response = await api.get<Envelope<Category[]>>("/categories/", {
        params: { page_size: 100 },
      });
      return response.data.data;
    },
  });

  const products = useQuery({
    queryKey: ["admin-products", page, search],
    queryFn: async () => {
      const params: Record<string, string | number> = {
        page,
        page_size: 20,
        include_inactive: "true",
      };
      if (search) params.q = search;
      const response = await api.get<Envelope<ProductSummary[]>>("/products/", { params });
      return { items: response.data.data, meta: response.data.meta };
    },
  });

  function update(patch: Partial<Draft>) {
    setDraft((current) => ({ ...current, ...patch }));
  }

  function startCreate() {
    clearCreateFiles();
    setEditingSlug(null);
    setDraft(EMPTY);
    setImages([]);
    setFormError(null);
    setImageError(null);
    setNotice(null);
    setFormOpen(true);
  }

  function clearCreateFiles() {
    createPreviews.forEach((url) => URL.revokeObjectURL(url));
    setCreateFiles([]);
    setCreatePreviews([]);
  }

  function resetForm() {
    setFormOpen(false);
    setEditingSlug(null);
    setDraft(EMPTY);
    clearCreateFiles();
    setImages([]);
    setFormError(null);
    setImageError(null);
    setNotice(null);
  }

  function applyProduct(product: ProductDetail) {
    setDraft({
      name: product.name,
      sku: product.sku,
      category: product.category?.id ?? "",
      price: product.price,
      discount_price: product.discount_price ?? "",
      stock_quantity: String(product.stock_quantity ?? 0),
      short_description: product.short_description ?? "",
      description: product.description ?? "",
      is_active: product.is_active,
      is_featured: product.is_featured,
      is_ujjain_special: product.is_ujjain_special,
    });
    setImages(product.images ?? []);
  }

  async function reloadImages(slug: string | null = editingSlug) {
    if (!slug) return;
    const response = await api.get<Envelope<ProductDetail>>(`/products/${slug}/`);
    setImages(response.data.data.images ?? []);
  }

  function addCreateFiles(selected: File[]) {
    if (selected.length === 0) return;
    setCreateFiles((current) => [...current, ...selected]);
    setCreatePreviews((current) => [
      ...current,
      ...selected.map((file) => URL.createObjectURL(file)),
    ]);
  }

  function removeCreateFile(index: number) {
    setCreateFiles((current) => current.filter((_, position) => position !== index));
    setCreatePreviews((current) => {
      const preview = current[index];
      if (preview) URL.revokeObjectURL(preview);
      return current.filter((_, position) => position !== index);
    });
  }

  async function startEdit(slug: string) {
    setFormError(null);
    setNotice(null);
    setLoadingEdit(true);
    setFormOpen(true);
    try {
      const response = await api.get<Envelope<ProductDetail>>(`/products/${slug}/`);
      applyProduct(response.data.data);
      setEditingSlug(slug);
      setImageError(null);
    } catch (error) {
      setFormError(apiErrorMessage(error));
      setFormOpen(false);
    } finally {
      setLoadingEdit(false);
    }
  }

  async function uploadNewFiles(files: File[]) {
    if (!editingSlug || files.length === 0) return;
    setUploading(true);
    setImageError(null);
    setNotice(null);
    try {
      let position = images.length;
      for (const file of files) {
        const form = new FormData();
        form.append("image", file);
        form.append("alt_text", draft.name || "Product image");
        form.append("is_primary", position === 0 && images.length === 0 ? "true" : "false");
        const response = await api.post<Envelope<{ id: string; image_url: string }>>(
          `/products/${editingSlug}/images/`,
          form,
        );
      setImages((current) => [
        ...current,
        {
          id: response.data.data.id,
          image_url: response.data.data.image_url,
          alt_text: draft.name || "Product image",
          is_primary: position === 0 && images.length === 0,
          sort_order: 0,
        },
      ]);
        position += 1;
      }
      await queryClient.invalidateQueries({ queryKey: ["admin-products"] });
      await queryClient.invalidateQueries({ queryKey: ["products"] });
      setNotice("Images uploaded.");
    } catch (error) {
      setImageError(apiErrorMessage(error));
    } finally {
      setUploading(false);
    }
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setFormError(null);
    setNotice(null);
    const payload = {
      name: draft.name.trim(),
      sku: draft.sku.trim(),
      category: draft.category,
      price: draft.price.trim(),
      discount_price: draft.discount_price.trim() || null,
      stock_quantity: Number(draft.stock_quantity || 0),
      short_description: draft.short_description,
      description: draft.description,
      is_active: draft.is_active,
      is_featured: draft.is_featured,
      is_ujjain_special: draft.is_ujjain_special,
    };
    try {
      if (editingSlug) {
        await api.patch(`/products/${editingSlug}/`, payload);
        await reloadImages(editingSlug);
        setNotice("Product updated.");
        resetForm();
      } else {
        await api.post("/products/", payload);
        const list = await api.get<Envelope<ProductSummary[]>>("/products/", {
          params: { q: payload.sku, page_size: 20, include_inactive: "true" },
        });
        const created = list.data.data.find((item) => item.sku === payload.sku);
        if (created) {
          for (const [index, file] of createFiles.entries()) {
            const form = new FormData();
            form.append("image", file);
            form.append("alt_text", payload.name);
            form.append("is_primary", index === 0 ? "true" : "false");
            await api.post(`/products/${created.slug}/images/`, form);
          }
          const details = await api.get<Envelope<ProductDetail>>(`/products/${created.slug}/`);
          applyProduct(details.data.data);
          setEditingSlug(created.slug);
          clearCreateFiles();
          setNotice(
            createFiles.length > 0
              ? "Product created with images."
              : "Product created. You can add images now.",
          );
        } else {
          setNotice("Product created.");
          resetForm();
        }
      }
      await queryClient.invalidateQueries({ queryKey: ["admin-products"] });
      await queryClient.invalidateQueries({ queryKey: ["products"] });
    } catch (error) {
      setFormError(apiErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  async function removeImage(imageId: string) {
    if (!editingSlug) return;
    const image = images.find((item) => item.id === imageId);
    if (!image) return;
    const ok = await confirm({
      title: "Remove this image?",
      message: "The photo will be removed from this product.",
      confirmLabel: "Remove",
      tone: "danger",
    });
    if (!ok) return;
    setImageError(null);
    setNotice(null);
    try {
      await api.delete(`/products/${editingSlug}/images/${imageId}/`);
      await reloadImages();
      setNotice("Image removed.");
    } catch (error) {
      setImageError(apiErrorMessage(error));
    }
  }

  async function remove(slug: string, name: string) {
    const ok = await confirm({
      title: `Delete ${name}?`,
      message: "It will be hidden from the shop.",
      confirmLabel: "Delete",
      tone: "danger",
    });
    if (!ok) return;
    setNotice(null);
    try {
      await api.delete(`/products/${slug}/`);
      await queryClient.invalidateQueries({ queryKey: ["admin-products"] });
      await queryClient.invalidateQueries({ queryKey: ["products"] });
      setNotice("Product deleted.");
    } catch (error) {
      setNotice(apiErrorMessage(error));
    }
  }

  const meta = products.data?.meta;

  return (
    <div className="container-page py-10">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.25em] text-gold">Catalogue</p>
          <h1 className="mt-2 font-serif text-3xl">Products</h1>
          <p className="mt-1 text-sm text-warm-grey">
            Add products, change prices and stock, and hide items from the shop.
          </p>
        </div>
        <Button onClick={() => (formOpen ? resetForm() : startCreate())}>
          {formOpen ? "Close form" : "Add product"}
        </Button>
      </header>

      {notice ? (
        <p className="mt-4 rounded-md border border-soft-beige bg-cream px-3 py-2 text-sm text-brown">
          {notice}
        </p>
      ) : null}

      <AdminCategoriesManager />

      {formOpen ? (
        <form onSubmit={save} className="surface-card mt-6 grid gap-4 p-5 md:grid-cols-2">
          <h2 className="font-serif text-xl md:col-span-2">
            {editingSlug ? "Edit product" : "New product"}
          </h2>
          {loadingEdit ? (
            <div className="md:col-span-2">
              <LoadingState label="Loading product…" />
            </div>
          ) : null}
          {formError ? (
            <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800 md:col-span-2">
              {formError}
            </p>
          ) : null}

          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Name</span>
            <input
              required
              value={draft.name}
              onChange={(event) => update({ name: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">SKU</span>
            <input
              required
              value={draft.sku}
              onChange={(event) => update({ sku: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Category</span>
            <select
              required
              value={draft.category}
              onChange={(event) => update({ category: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            >
              <option value="">Choose a category</option>
              {(categories.data ?? []).filter((category) => category.is_active).map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Regular price (INR)</span>
            <input
              required
              type="number"
              min="1"
              step="0.01"
              value={draft.price}
              onChange={(event) => update({ price: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Sale price (INR, optional)</span>
            <input
              type="number"
              min="0"
              step="0.01"
              value={draft.discount_price}
              onChange={(event) => update({ discount_price: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Stock quantity</span>
            <input
              type="number"
              min="0"
              step="1"
              value={draft.stock_quantity}
              onChange={(event) => update({ stock_quantity: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm md:col-span-2">
            <span className="text-warm-grey">Short description</span>
            <input
              value={draft.short_description}
              onChange={(event) => update({ short_description: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm md:col-span-2">
            <span className="text-warm-grey">Description</span>
            <textarea
              rows={4}
              value={draft.description}
              onChange={(event) => update({ description: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          <div className="flex flex-wrap gap-4 text-sm md:col-span-2">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={draft.is_active}
                onChange={(event) => update({ is_active: event.target.checked })}
                className="h-4 w-4 accent-burgundy"
              />
              Show in shop
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={draft.is_featured}
                onChange={(event) => update({ is_featured: event.target.checked })}
                className="h-4 w-4 accent-burgundy"
              />
              Featured
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={draft.is_ujjain_special}
                onChange={(event) => update({ is_ujjain_special: event.target.checked })}
                className="h-4 w-4 accent-burgundy"
              />
              Ujjain special
            </label>
          </div>

          <div className="rounded-md border border-soft-beige bg-cream/50 p-4 md:col-span-2">
            <p className="text-sm font-medium text-brown">Images</p>

            {editingSlug ? (
              <div className="mt-3">
                <div className="flex flex-wrap gap-4">
                  {images.length === 0 ? (
                    <p className="text-xs text-warm-grey">No images yet.</p>
                  ) : null}
                  {images.map((image) => (
                    <div key={image.id} className="w-28">
                      <img
                        src={image.image_url}
                        alt={image.alt_text || draft.name}
                        className="h-24 w-28 rounded-md border border-soft-beige bg-white object-contain"
                      />
                      {image.is_primary ? (
                        <p className="mt-1 text-[11px] uppercase tracking-wide text-gold">
                          Primary
                        </p>
                      ) : null}
                      <button
                        type="button"
                        onClick={() => void removeImage(image.id)}
                        className="mt-1 text-xs text-burgundy underline"
                      >
                        Remove
                      </button>
                    </div>
                  ))}
                </div>

                <label className="mt-3 block text-sm">
                  <span className="text-warm-grey">
                    Add images (JPG, PNG or WebP, 5 MB each)
                  </span>
                  <input
                    type="file"
                    multiple
                    accept="image/jpeg,image/png,image/webp"
                    disabled={uploading}
                    onChange={(event) => {
                      const files = event.target.files ? Array.from(event.target.files) : [];
                      event.target.value = "";
                      void uploadNewFiles(files);
                    }}
                    className="mt-1 block w-full text-sm"
                  />
                </label>
                {uploading ? (
                  <p className="mt-2 text-xs text-warm-grey">Uploading…</p>
                ) : null}
                {imageError ? (
                  <p role="alert" className="mt-2 text-sm text-red-800">
                    {imageError}
                  </p>
                ) : null}
              </div>
            ) : (
              <div className="mt-3">
                {createPreviews.length > 0 ? (
                  <div className="flex flex-wrap gap-4">
                    {createPreviews.map((url, index) => (
                      <div key={url} className="w-28">
                        <img
                          src={url}
                          alt="Selected product image"
                          className="h-24 w-28 rounded-md border border-soft-beige bg-white object-contain"
                        />
                        <button
                          type="button"
                          onClick={() => removeCreateFile(index)}
                          className="mt-1 text-xs text-burgundy underline"
                        >
                          Remove
                        </button>
                      </div>
                    ))}
                  </div>
                ) : null}
                <label className="mt-3 block text-sm">
                  <span className="text-warm-grey">
                    Add images (JPG, PNG or WebP, 5 MB each)
                  </span>
                  <input
                    type="file"
                    multiple
                    accept="image/jpeg,image/png,image/webp"
                    onChange={(event) => {
                      const files = event.target.files ? Array.from(event.target.files) : [];
                      event.target.value = "";
                      addCreateFiles(files);
                    }}
                    className="mt-1 block w-full text-sm"
                  />
                </label>
                <p className="mt-2 text-xs text-warm-grey">
                  Images upload when you select Create product.
                </p>
              </div>
            )}
          </div>

          <div className="flex gap-3 md:col-span-2">
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : editingSlug ? "Save changes" : "Create product"}
            </Button>
            <Button
              type="button"
              variant="ghost"
              onClick={resetForm}
            >
              Cancel
            </Button>
          </div>
        </form>
      ) : null}

      <form
        onSubmit={(event) => {
          event.preventDefault();
          setPage(1);
          setSearch(searchDraft.trim());
        }}
        className="surface-card mt-6 flex flex-wrap items-end gap-3 p-4"
      >
        <label className="flex flex-1 flex-col gap-1 text-sm">
          <span className="text-warm-grey">Search products</span>
          <input
            type="search"
            value={searchDraft}
            onChange={(event) => setSearchDraft(event.target.value)}
            placeholder="Name or SKU"
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <Button type="submit" variant="ghost">
          Search
        </Button>
      </form>

      {products.isPending ? <LoadingState label="Loading products…" /> : null}
      {products.isError ? (
        <ErrorState message={apiErrorMessage(products.error)} onRetry={() => products.refetch()} />
      ) : null}
      {products.data && products.data.items.length === 0 ? (
        <EmptyState title="No products yet" hint="Use Add product to create the first item." />
      ) : null}

      {products.data && products.data.items.length > 0 ? (
        <div className="mt-6 overflow-x-auto rounded-lg border border-soft-beige bg-white">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-cream text-xs uppercase tracking-wide text-warm-grey">
              <tr>
                <th className="px-4 py-3 font-medium">Product</th>
                <th className="px-4 py-3 font-medium">Category</th>
                <th className="px-4 py-3 font-medium">Price</th>
                <th className="px-4 py-3 font-medium">Stock</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soft-beige">
              {products.data.items.map((product) => (
                <tr key={product.id}>
                  <td className="px-4 py-3">
                    <p className="font-medium text-brown">{product.name}</p>
                    <p className="text-xs text-warm-grey">{product.sku}</p>
                  </td>
                  <td className="px-4 py-3 text-warm-grey">{product.category?.name ?? "—"}</td>
                  <td className="px-4 py-3">
                    {product.discount_price ? (
                      <span className="flex flex-col">
                        <span className="font-medium">
                          Sale: {formatINR(product.discount_price)}
                        </span>
                        <span className="text-xs text-warm-grey line-through">
                          Regular:
                          {formatINR(product.price)}
                        </span>
                      </span>
                    ) : (
                      formatINR(product.price)
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {product.stock_status === "in_stock" ? "In stock" : "Out of stock"}
                  </td>
                  <td className="px-4 py-3">
                    <span className="flex flex-wrap gap-1">
                      <Badge tone={product.is_active ? "success" : "muted"}>
                        {product.is_active ? "Visible" : "Hidden"}
                      </Badge>
                      {product.is_featured ? <Badge tone="gold">Featured</Badge> : null}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className="flex gap-2">
                      <Button
                        variant="ghost"
                        className="px-3 py-1.5 text-xs"
                        onClick={() => void startEdit(product.slug)}
                      >
                        Edit
                      </Button>
                      <Button
                        variant="ghost"
                        className="px-3 py-1.5 text-xs"
                        onClick={() => void remove(product.slug, product.name)}
                      >
                        Delete
                      </Button>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {meta && meta.total_pages > 1 ? (
        <nav className="mt-8 flex items-center justify-center gap-4" aria-label="Pagination">
          <Button
            variant="ghost"
            disabled={meta.page <= 1}
            onClick={() => setPage((value) => Math.max(1, value - 1))}
          >
            Previous
          </Button>
          <span className="text-sm text-warm-grey">
            Page {meta.page} of {meta.total_pages}
          </span>
          <Button
            variant="ghost"
            disabled={meta.page >= meta.total_pages}
            onClick={() => setPage((value) => value + 1)}
          >
            Next
          </Button>
        </nav>
      ) : null}
    </div>
  );
}
