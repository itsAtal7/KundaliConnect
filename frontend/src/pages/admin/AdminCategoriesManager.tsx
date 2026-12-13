import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { useConfirm } from "@/components/ui/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import {
  api,
  apiErrorMessage,
  type Category,
  type Envelope,
} from "@/lib/api";

export function AdminCategoriesManager() {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [editing, setEditing] = useState<Category | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const categories = useQuery({
    queryKey: ["categories", "manage"],
    queryFn: async () => {
      const response = await api.get<Envelope<Category[]>>("/categories/", {
        params: { include_inactive: "true", page_size: 100 },
      });
      return response.data.data;
    },
  });

  const save = useMutation({
    mutationFn: async () => {
      const payload = { name: name.trim(), description: description.trim() };
      if (editing) {
        await api.patch(`/categories/${editing.slug}/`, payload);
      } else {
        await api.post("/categories/", payload);
      }
    },
    onSuccess: async () => {
      setName("");
      setDescription("");
      setEditing(null);
      setError(null);
      setNotice(editing ? "Category updated." : "Category created.");
      await queryClient.invalidateQueries({ queryKey: ["categories"] });
    },
    onError: (reason) => setError(apiErrorMessage(reason)),
  });

  const deactivate = useMutation({
    mutationFn: async (category: Category) => {
      await api.delete(`/categories/${category.slug}/`);
    },
    onSuccess: async () => {
      setError(null);
      setNotice("Category hidden from the shop.");
      await queryClient.invalidateQueries({ queryKey: ["categories"] });
    },
    onError: (reason) => setError(apiErrorMessage(reason)),
  });

  function startEdit(category: Category) {
    setEditing(category);
    setName(category.name);
    setDescription(category.description);
    setNotice(null);
    setError(null);
  }

  function reset() {
    setEditing(null);
    setName("");
    setDescription("");
    setError(null);
    setNotice(null);
  }

  async function onDeactivate(category: Category) {
    const confirmed = await confirm({
      title: `Hide ${category.name}?`,
      message: "Products keep their category; customers will no longer see it in the shop.",
      confirmLabel: "Hide category",
      tone: "danger",
    });
    if (confirmed) deactivate.mutate(category);
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    setNotice(null);
    setError(null);
    save.mutate();
  }

  return (
    <section className="surface-card mt-6 p-5">
      <header>
        <h2 className="font-serif text-xl">Product categories</h2>
        <p className="mt-1 text-sm text-warm-grey">
          Create categories before adding products. Choose a category in each product form.
        </p>
      </header>

      <form onSubmit={onSubmit} className="mt-4 grid gap-3 sm:grid-cols-[1fr_1.5fr_auto]">
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Category name</span>
          <input
            required
            maxLength={150}
            value={name}
            onChange={(event) => setName(event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Description (optional)</span>
          <input
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <div className="flex items-end gap-2">
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? "Saving…" : editing ? "Save category" : "Add category"}
          </Button>
          {editing ? (
            <Button type="button" variant="ghost" onClick={reset}>
              Cancel
            </Button>
          ) : null}
        </div>
      </form>

      {error ? <p role="alert" className="mt-3 text-sm text-red-800">{error}</p> : null}
      {notice ? <p role="status" className="mt-3 text-sm text-green-800">{notice}</p> : null}
      {categories.isPending ? <LoadingState label="Loading categories…" /> : null}
      {categories.isError ? (
        <ErrorState
          message="Categories could not be loaded."
          onRetry={() => categories.refetch()}
        />
      ) : null}
      {categories.data?.length === 0 ? (
        <EmptyState title="No categories yet" hint="Add a category before creating products." />
      ) : null}
      {categories.data && categories.data.length > 0 ? (
        <ul className="mt-4 divide-y divide-soft-beige">
          {categories.data.map((category) => (
            <li
              key={category.id}
              className="flex flex-wrap items-center justify-between gap-3 py-3"
            >
              <div>
                <p className="font-medium">{category.name}</p>
                {category.description ? (
                  <p className="text-xs text-warm-grey">{category.description}</p>
                ) : null}
                {!category.is_active ? (
                  <p className="text-xs text-warm-grey">Hidden from customers</p>
                ) : null}
              </div>
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="ghost"
                  className="px-3 py-1.5 text-xs"
                  onClick={() => startEdit(category)}
                >
                  Edit
                </Button>
                {category.is_active ? (
                  <Button
                    type="button"
                    variant="ghost"
                    className="px-3 py-1.5 text-xs"
                    disabled={deactivate.isPending}
                    onClick={() => void onDeactivate(category)}
                  >
                    Hide
                  </Button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
