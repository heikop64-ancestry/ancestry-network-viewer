const database = "Ahnen-Netz GEDCOM:" + new URL("./", import.meta.url).pathname;
const storeName = "files";
const lastFile = "last-opened";

async function useStore(mode, operation) {
    const db = await new Promise((resolve, reject) => {
        const request = indexedDB.open(database, 1);
        request.onupgradeneeded = () => request.result.createObjectStore(storeName);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
    try {
        return await new Promise((resolve, reject) => {
            const transaction = db.transaction(storeName, mode);
            const request = operation(transaction.objectStore(storeName));
            transaction.oncomplete = () => resolve(request.result);
            transaction.onabort = () => reject(transaction.error);
        });
    } finally {
        db.close();
    }
}

export function readLastFile() {
    return useStore("readonly", store => store.get(lastFile));
}

export function rememberFile(file) {
    return useStore("readwrite", store => store.put(file, lastFile));
}
