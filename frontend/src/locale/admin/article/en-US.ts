// 文章管理相关语言（英文）
export default {
  list: {
    title: 'Articles and drafts',
    subtitle: 'Status overview of your articles and drafts',
    tab: {
      all: 'All',
      published: 'Published',
      pending: 'Pending review',
      draft: 'Draft',
      scheduled: 'Scheduled',
      deleted: 'Deleted'
    },
    search_placeholder: 'Search articles',
    author_search_placeholder: 'Search authors',
    tag_search_placeholder: 'Search tags',
    filter: 'Filter',
    clear_deleted: 'Empty',
    filter_articles: 'Filter Articles',
    authors: 'Authors',
    tags: 'Tags',
    date: {
      tab_title: 'Date',
      previous_day: 'Previous day',
      past_3_day: 'Past 3 days',
      past_week: 'Past week',
      past_month: 'Past month',
      custome_date: 'Custom Date',
      custome_date_range: 'Custom Date Range',
      start_date: 'Start Date',
      end_date: 'End Date'
    },
    conditions: {
      tab_title: 'Conditions',
      pin: 'Pinned',
      featured: 'Featured',
      recommend: 'Recommended'
    },
    table: {
      head: {
        title: 'Title',
        category: 'Platform category',
        slug: 'Slug',
        top: 'Top',
        featured: 'Featured',
        recommend: 'Recommend',
        actions: 'Actions'
      },
      menu: {
        pin_to_blog: 'Pin to blog',
        unpin: 'Unpin',
        approve: 'Approve',
        reject: 'Reject to draft',
        delete: 'Delete',
        recommend_to_home: 'Recommend to home',
        un_recommend: 'Un-recommend',
        featured: 'Featured',
        un_featured: 'Un-featured',
        preview: 'Preview',
        cancel: 'Cancel',
        restore: 'Restore',
        permanently_delete: 'Permanently delete',
        set_sort: 'Set Sort Order',
        sort_prompt: 'Enter sort weight (only affects platform-level display order)',
        sort_invalid: 'Please enter an integer',
        sort_success: 'Sort order updated',
        sort_error: 'Failed to update sort order'
      }
    },
    empty: {
      published: {
        title: 'No published articles found',
        description: 'Publish your first article to get started.'
      },
      pending: {
        title: 'No articles pending review',
        description: 'Articles submitted for publication by authors will appear here.'
      },
      draft: {
        title: 'No draft articles found',
        description: 'Create a new draft to start writing.'
      },
      scheduled: {
        title: 'No scheduled articles found',
        description: 'Schedule a new article to publish at a later time.'
      },
      deleted: {
        title: 'No deleted articles found',
        description: 'Deleted articles are stored here. Restore them to make them visible again.'
      },
      default: {
        title: 'No articles found',
        description: 'Create a new article to get started.'
      }
    }
  },
  btn: {
    publish: 'Publish',
    preview: 'Preview',
    addcover: 'Add Cover',
    addsubtitle: 'Add Subtitle',
    update: 'Update'
  },
  text: {
    article_editor: 'Article Editor'
  },
  publishform: {
    category: 'Category',
    series: 'Series',
    status: 'Publish Status',
    status_published: 'Published',
    status_pending: 'Pending review',
    status_draft: 'Draft',
    status_scheduled: 'Scheduled',
    publish_time: 'Publish Time',
    author: 'Author',
    author_tooltip:
      'Author changes will take effect after the article is published.<br>Until then, your article will remain in draft. Once published,<br/>the new author will be able to edit it.',
    change_author: 'Change Author',
    co_author: 'Co-Author',
    co_author_addbtn: 'Add Co-Author',
    co_author_tooltip:
      'Select up to 4 co-authors from your team. <br>Co-authors will not be able to edit the article but are listed as collaborators in draft preview and article pages.',
    slug: 'Article Slug',
    slug_placeholder: 'Please enter the article slug',
    tags: 'Tags',
    tags_placeholder: 'Please enter the tags',
    seo_title: 'SEO Title',
    seo_title_placeholder: 'Please enter the SEO title',
    seo_description: 'SEO Description',
    seo_description_placeholder: 'Please enter the SEO description',
    og_image: 'Custom OG Image',
    og_image_helptip:
      'Upload an image to show when your article appears online or on social media. If there’s no image, the cover image will be used instead.',
    og_image_placeholder:
      'Recommended dimension: 1200 x 630 px, jpg/png files with a size less than 2M',
    table: 'Table of Contents',
    table_helptip: 'Generate a table of contents for your article.',
    disable_comments: 'Disable Comments',
    disable_comments_helptip: 'This will hide the comments section below your article.'
  },
  dialog: {
    delete: {
      title: 'Delete Article',
      description: 'Are you sure you want to delete this article? This action cannot be undone.',
      confirm: 'Delete',
      cancel: 'Cancel',
      success: 'Article deleted successfully.',
      error: 'Failed to delete article.'
    },
    restore: {
      title: 'Restore Article',
      description: 'Are you sure you want to restore this article? It will become a draft.',
      confirm: 'Restore',
      cancel: 'Cancel',
      success: 'Article restored successfully.',
      error: 'Failed to restore article.'
    },
    soft_delete: {
      title: 'Delete Article',
      description: 'Are you sure you want to delete this article? It will be moved to the recycle bin and can be restored anytime.',
      confirm: 'Delete',
      cancel: 'Cancel',
      success: 'Article moved to recycle bin.',
      error: 'Failed to delete article.'
    },
    permanent_delete: {
      title: 'Permanently Delete Article',
      description: 'Are you sure you want to permanently delete this article? This action cannot be undone!',
      confirm: 'Delete Permanently',
      cancel: 'Cancel',
      success: 'Article permanently deleted.',
      error: 'Failed to permanently delete article.'
    },
    review_approve: {
      title: 'Approve article',
      description: 'Approve this article? It will be published immediately.',
      confirm: 'Approve & publish',
      cancel: 'Cancel',
      success: 'Article approved and published.',
      error: 'Failed to approve article.'
    },
    review_reject: {
      title: 'Reject article',
      description: 'Reject this article? It will return to the author as a draft.',
      confirm: 'Reject',
      cancel: 'Cancel',
      success: 'Article rejected and returned to drafts.',
      error: 'Failed to reject article.'
    },
    batch_permanent_delete: {
      title: 'Empty Deleted Articles',
      description: 'All deleted articles will be permanently removed. This cannot be undone. Continue?',
      confirm: 'Empty Permanently',
      cancel: 'Cancel',
      success: 'All deleted articles have been permanently removed.',
      error: 'Failed to empty deleted articles.'
    },
    cancel: {
      title: 'Cancel Scheduled Publishing',
      description: 'Are you sure you want to cancel the scheduled publishing of this article? It will become a draft.',
      confirm: 'Cancel Schedule',
      cancel: 'Keep Schedule',
      success: 'Scheduled publishing cancelled. Article is now a draft.',
      error: 'Failed to cancel scheduled publishing.'
    },
    update: {
      status: {
        success: 'Article status updated successfully.',
        error: 'Failed to update article status.'
      },
      success: 'Article updated successfully.',
      error: 'Failed to update article.'
    }
  }
}
