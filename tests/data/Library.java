package library;

import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public class Library {

    private final List<String> books = new ArrayList<>();

    public Library() {
    }

    public Library(List<String> initial) {
        if (initial != null) {
            books.addAll(initial);
        }
    }

    // Returns the number of books whose title starts with the prefix.
    public int countByPrefix(String prefix) {
        if (prefix == null || prefix.isEmpty()) {
            return 0;
        }
        int count = 0;
        for (String title : books) {
            if (title.startsWith(prefix)) {
                count++;
            }
        }
        return count;
    }

    public String findLongest() {
        String longest = null;
        for (int i = 0; i < books.size(); i++) {
            String title = books.get(i);
            if (longest == null || title.length() > longest.length()) {
                longest = title;
            }
        }
        return longest;
    }

    public List<String> loadFromFile(String path) throws IOException {
        List<String> loaded = new ArrayList<>();
        try (BufferedReader reader = new BufferedReader(new FileReader(path))) {
            String line;
            while ((line = reader.readLine()) != null) {
                /* skip empty lines */
                if (!line.isBlank()) {
                    loaded.add(line.trim());
                }
            }
        } catch (IOException e) {
            throw new IOException("Cannot read " + path, e);
        }
        return loaded;
    }

    public String category(int pages) {
        switch (pages / 100) {
            case 0:
                return "short";
            case 1:
            case 2:
                return "medium";
            default:
                return "long";
        }
    }

    public Runnable printer() {
        return new Runnable() {
            @Override
            public void run() {
                for (String title : books) {
                    System.out.println(title);
                }
            }
        };
    }
}
